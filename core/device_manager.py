# -*- coding: utf-8 -*-
"""
core/device_manager.py
App-independent Android physical device & emulator hardware manager using ADB.
Auto-detects connected devices, checks/installs APKs, resolves launchable activities,
and provides screencap, UI hierarchy, keyevent, swipe, and input injection helpers.
"""

import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any


def resolve_adb_executable() -> str:
    """Resolves a consistent ADB binary path across PATH and Android SDK environment variables."""
    found = shutil.which("adb")
    if found:
        return found
    candidates = []
    for env_key in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        sdk_dir = os.environ.get(env_key, "")
        if sdk_dir:
            candidates.append(Path(sdk_dir) / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb"))
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        candidates.append(Path(local_app) / "Android" / "Sdk" / "platform-tools" / "adb.exe")
    for cand in candidates:
        if cand.exists():
            return str(cand)
    return "adb"


class DeviceManager:
    def __init__(self, serial: Optional[str] = None):
        if serial and serial.lower() != "auto":
            self.serial = serial
        else:
            self.serial = ""  # Resolved lazily via resolve_serial() when ADB is actually needed

    @staticmethod
    def run_raw_adb(cmd_args: List[str], timeout_sec: int = 20) -> Tuple[int, str, str]:
        """Executes an ADB command using the consistently resolved ADB executable."""
        adb_bin = resolve_adb_executable()
        full_cmd = [adb_bin] + cmd_args
        try:
            res = subprocess.run(
                full_cmd,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
                encoding="utf-8",
                errors="replace",
            )
            return res.returncode, res.stdout.strip(), res.stderr.strip()
        except subprocess.TimeoutExpired:
            return -1, "", f"ADB command timed out after {timeout_sec}s: {' '.join(full_cmd)}"
        except FileNotFoundError:
            return -1, "", f"ADB binary not found ({adb_bin})."
        except Exception as e:
            return -1, "", str(e)

    @classmethod
    def list_connected_devices(cls) -> List[Dict[str, str]]:
        """Returns all connected Android devices and emulators with model & status."""
        code, out, _ = cls.run_raw_adb(["devices", "-l"], timeout_sec=10)
        if code != 0:
            return []
        devices = []
        valid_states = {"device", "offline", "unauthorized", "recovery", "sideload"}
        for line in out.splitlines():
            line = line.strip()
            if not line or line.startswith("*") or line.lower().startswith("list of devices"):
                continue
            parts = line.split()
            if len(parts) < 2 or parts[1] not in valid_states:
                continue
            serial, state = parts[0], parts[1]
            meta = {"serial": serial, "state": state, "model": "Android Device"}
            for token in parts[2:]:
                if ":" in token:
                    k, v = token.split(":", 1)
                    meta[k] = v.replace("_", " ")
            devices.append(meta)
        return devices

    @classmethod
    def auto_select_device(cls) -> Optional[str]:
        """Selects the first ready ('device' state) physical device, or emulator if none."""
        devices = [d for d in cls.list_connected_devices() if d.get("state") == "device"]
        if not devices:
            return None
        physical = [d for d in devices if not d["serial"].startswith("emulator-")]
        return physical[0]["serial"] if physical else devices[0]["serial"]

    def resolve_serial(self) -> str:
        """Resolves and caches the active device serial when running in 'auto' mode."""
        if not self.serial:
            self.serial = self.auto_select_device() or ""
        return self.serial

    def run_adb(self, cmd_args: List[str], timeout_sec: int = 20) -> Tuple[int, str, str]:
        """Runs an ADB command targeting the configured device serial."""
        if not self.resolve_serial():
            return -1, "", "No connected Android device found."
        return self.run_raw_adb(["-s", self.serial] + cmd_args, timeout_sec=timeout_sec)

    def is_connected(self) -> bool:
        if not self.resolve_serial():
            return False
        code, out, _ = self.run_adb(["get-state"], timeout_sec=5)
        return code == 0 and "device" in out

    def get_device_info(self) -> Dict[str, Any]:
        """Collects real device hardware & OS metadata."""
        if not self.is_connected():
            return {"serial": self.serial or "none", "connected": False}

        def prop(key: str) -> str:
            _, out, _ = self.run_adb(["shell", "getprop", key], timeout_sec=5)
            return out.strip()

        _, wm_out, _ = self.run_adb(["shell", "wm", "size"], timeout_sec=5)
        width, height = 720, 1600
        m = re.search(r"(\d+)x(\d+)", wm_out)
        if m:
            width, height = int(m.group(1)), int(m.group(2))

        return {
            "serial": self.serial,
            "connected": True,
            "manufacturer": prop("ro.product.manufacturer"),
            "model": prop("ro.product.model"),
            "android_version": prop("ro.build.version.release"),
            "api_level": prop("ro.build.version.sdk"),
            "screen_width": width,
            "screen_height": height,
            "is_emulator": self.serial.startswith("emulator-") or "sdk" in prop("ro.product.model").lower(),
        }

    def is_app_installed(self, package_name: str) -> bool:
        code, out, _ = self.run_adb(["shell", "pm", "list", "packages", package_name], timeout_sec=10)
        if code != 0:
            return False
        return any(line.strip() == f"package:{package_name}" for line in out.splitlines())

    def install_apk(self, apk_path: Path) -> bool:
        """Installs or upgrades an APK on the connected device."""
        if not apk_path.exists():
            return False
        code, out, err = self.run_adb(["install", "-r", "-g", str(apk_path)], timeout_sec=120)
        return code == 0 and "success" in (out + err).lower()

    def resolve_launchable_activity(self, package_name: str) -> Optional[str]:
        """Dynamically resolves the launcher activity for ANY Android package."""
        code, out, _ = self.run_adb(
            ["shell", "cmd", "package", "resolve-activity", "--brief", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER", package_name],
            timeout_sec=10,
        )
        if code == 0 and "/" in out:
            for line in out.splitlines():
                line = line.strip()
                if "/" in line and package_name in line:
                    pkg, act = line.split("/", 1)
                    if act.startswith("."):
                        act = pkg + act
                    return act

        # Fallback: parse dumpsys package
        code, out, _ = self.run_adb(["shell", "dumpsys", "package", package_name], timeout_sec=15)
        if code == 0:
            m = re.search(rf"{re.escape(package_name)}/([\w\.$]+)", out)
            if m:
                act = m.group(1)
                return (package_name + act) if act.startswith(".") else act
        return None

    def ensure_app_ready(self, package_name: str, apk_path: Optional[Path] = None) -> Tuple[bool, str, str]:
        """
        Ensures target package is installed (installing apk_path if needed) and resolves its launch activity.
        Returns (ready, launch_activity, message).
        """
        if not self.is_connected():
            return False, "", "No authorized Android device connected via ADB."

        if not self.is_app_installed(package_name):
            if apk_path and apk_path.exists():
                installed = self.install_apk(apk_path)
                if not installed:
                    return False, "", f"Failed to install APK '{apk_path}' for package '{package_name}'."
            else:
                return False, "", f"Package '{package_name}' is not installed on device '{self.serial}' and no APK was provided."

        activity = self.resolve_launchable_activity(package_name) or ""
        return True, activity, f"Package '{package_name}' ready on '{self.serial}' (activity: {activity or 'monkey-launch'})."

    def launch_app(self, package_name: str, activity: Optional[str] = None) -> bool:
        """Launches any Android app either via explicit activity or monkey launcher."""
        if activity:
            comp = f"{package_name}/{activity}"
            code, _, _ = self.run_adb(["shell", "am", "start", "-n", comp], timeout_sec=10)
            if code == 0:
                return True
        code, _, _ = self.run_adb(
            ["shell", "monkey", "-p", package_name, "-c", "android.intent.category.LAUNCHER", "1"],
            timeout_sec=10,
        )
        return code == 0

    def force_stop_app(self, package_name: str) -> bool:
        code, _, _ = self.run_adb(["shell", "am", "force-stop", package_name], timeout_sec=10)
        return code == 0

    def background_and_resume(self, package_name: str, activity: Optional[str] = None, wait_sec: float = 1.5) -> bool:
        self.send_keyevent(3)  # KEYCODE_HOME
        time.sleep(wait_sec)
        return self.launch_app(package_name, activity=activity)

    def keep_awake(self) -> bool:
        self.run_adb(["shell", "svc", "power", "stayon", "true"])
        self.run_adb(["shell", "settings", "put", "system", "screen_off_timeout", "1800000"])
        self.run_adb(["shell", "input", "keyevent", "224"])
        return True

    def get_foreground_activity(self) -> str:
        code, out, _ = self.run_adb(["shell", "dumpsys", "window"], timeout_sec=10)
        if code != 0:
            return "Unknown"
        for line in out.splitlines():
            if "mCurrentFocus" in line or "mFocusedApp" in line:
                return line.strip()
        return "Unknown"

    def capture_screenshot(self, local_path: Path) -> bool:
        local_path.parent.mkdir(parents=True, exist_ok=True)
        remote_tmp = f"/sdcard/snap_{int(time.time() * 1000)}.png"
        code, _, _ = self.run_adb(["shell", "screencap", "-p", remote_tmp], timeout_sec=15)
        if code == 0:
            p_code, _, _ = self.run_adb(["pull", remote_tmp, str(local_path)], timeout_sec=15)
            self.run_adb(["shell", "rm", remote_tmp], timeout_sec=5)
            return p_code == 0 and local_path.exists() and local_path.stat().st_size > 0
        return False

    def dump_hierarchy(self, local_path: Path) -> bool:
        local_path.parent.mkdir(parents=True, exist_ok=True)
        remote_xml = f"/sdcard/dump_{int(time.time() * 1000)}.xml"
        code, _, _ = self.run_adb(["shell", "uiautomator", "dump", remote_xml], timeout_sec=15)
        if code == 0:
            p_code, _, _ = self.run_adb(["pull", remote_xml, str(local_path)], timeout_sec=15)
            self.run_adb(["shell", "rm", remote_xml], timeout_sec=5)
            return p_code == 0 and local_path.exists()
        return False

    def send_keyevent(self, keycode: int) -> bool:
        code, _, _ = self.run_adb(["shell", "input", "keyevent", str(keycode)])
        return code == 0

    def inject_text(self, text: str) -> bool:
        escaped = text.replace(" ", "%s")
        code, _, _ = self.run_adb(["shell", "input", "text", escaped])
        return code == 0

    def tap_coordinates(self, x: int, y: int) -> bool:
        code, _, _ = self.run_adb(["shell", "input", "tap", str(x), str(y)])
        return code == 0

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int = 500) -> bool:
        code, _, _ = self.run_adb(["shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), str(duration_ms)])
        return code == 0

    def press_back(self) -> bool:
        return self.send_keyevent(4)

    def dismiss_keyboard(self) -> None:
        self.send_keyevent(111)  # KEYCODE_ESCAPE

    def clear_input_field(self, char_count: int = 25) -> None:
        for _ in range(char_count):
            self.send_keyevent(67)  # KEYCODE_DEL
