# -*- coding: utf-8 -*-
"""
core/driver_manager.py
App-agnostic Appium & UiAutomator2 session manager.
Dynamically configures device serial, target package, launch activity, and optional APK.
"""

import time
import urllib.request
from pathlib import Path
from typing import Optional, Dict, Any

try:
    import yaml
except ImportError:
    yaml = None

from appium import webdriver
from appium.options.android import UiAutomator2Options
from .device_manager import DeviceManager

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "device_config.yaml"


class DriverManager:
    _instance: Optional["DriverManager"] = None
    _driver: Optional[webdriver.Remote] = None

    def __init__(self, config_file: Optional[Path] = None):
        self.config_path = config_file or CONFIG_PATH
        self.config = self._load_config()
        self.active_package: str = self.config.get("app", {}).get("package", "")
        self.active_activity: str = self.config.get("app", {}).get("activity", "auto")
        self.active_serial: str = self.config.get("device", {}).get("serial", "auto")

    def _load_config(self) -> Dict[str, Any]:
        default_cfg = {
            "device": {"serial": "auto", "platform_name": "Android", "automation_name": "UiAutomator2"},
            "app": {
                "package": "",
                "activity": "auto",
                "apk_path": "",
                "no_reset": True,
                "dont_stop_app_on_reset": True,
                "auto_grant_permissions": False,
            },
            "server": {"appium_host": "127.0.0.1", "appium_port": 4725, "new_command_timeout": 900},
        }
        if self.config_path.exists() and yaml is not None:
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                    if isinstance(data, dict):
                        return data
            except Exception:
                pass
        return default_cfg

    @classmethod
    def get_instance(cls) -> "DriverManager":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def configure_target(
        self,
        package_name: str,
        activity: Optional[str] = None,
        serial: Optional[str] = None,
        apk_path: Optional[Path] = None,
    ) -> None:
        """Configures target app & device dynamically prior to starting a session."""
        self.active_package = package_name
        self.active_activity = activity or "auto"
        if serial:
            self.active_serial = serial
        if apk_path:
            self.config.setdefault("app", {})["apk_path"] = str(apk_path)

    def is_appium_reachable(self) -> bool:
        srv_cfg = self.config.get("server", {})
        host = srv_cfg.get("appium_host", "127.0.0.1")
        port = srv_cfg.get("appium_port", 4725)
        try:
            with urllib.request.urlopen(f"http://{host}:{port}/status", timeout=3) as resp:
                return resp.status == 200
        except Exception:
            return False

    def get_driver(
        self,
        package_name: Optional[str] = None,
        activity: Optional[str] = None,
        serial: Optional[str] = None,
        force_restart: bool = False,
    ) -> webdriver.Remote:
        """Returns active Appium driver session or launches a new session for target package."""
        target_pkg = package_name or self.active_package
        target_serial = serial or self.active_serial

        if self._driver is not None and not force_restart:
            try:
                _ = self._driver.current_package
                return self._driver
            except Exception:
                self.quit_driver()

        dev_mgr = DeviceManager(serial=target_serial)
        resolved_serial = dev_mgr.resolve_serial()
        if not resolved_serial:
            detected = DeviceManager.list_connected_devices()
            raise RuntimeError(
                f"No connected Android device detected via ADB (requested: '{target_serial}', visible: {detected})."
            )

        apk_str = self.config.get("app", {}).get("apk_path", "")
        apk_path = Path(apk_str) if apk_str else None
        if target_pkg:
            ready, resolved_act, msg = dev_mgr.ensure_app_ready(target_pkg, apk_path=apk_path)
            if not ready:
                raise RuntimeError(msg)
        else:
            resolved_act = ""

        target_act = activity if activity and activity != "auto" else resolved_act

        dev_cfg = self.config.get("device", {})
        app_cfg = self.config.get("app", {})
        srv_cfg = self.config.get("server", {})

        options = UiAutomator2Options()
        options.platform_name = dev_cfg.get("platform_name", "Android")
        options.automation_name = dev_cfg.get("automation_name", "UiAutomator2")
        options.udid = resolved_serial
        if target_pkg:
            options.app_package = target_pkg
        if target_act:
            options.app_activity = target_act
        options.no_reset = bool(app_cfg.get("no_reset", True))
        options.dont_stop_app_on_reset = bool(app_cfg.get("dont_stop_app_on_reset", True))
        options.auto_grant_permissions = bool(app_cfg.get("auto_grant_permissions", False))
        options.set_capability("appium:newCommandTimeout", srv_cfg.get("new_command_timeout", 900))
        if apk_path and apk_path.exists() and not dev_mgr.is_app_installed(target_pkg):
            options.app = str(apk_path)

        server_url = f"http://{srv_cfg.get('appium_host', '127.0.0.1')}:{srv_cfg.get('appium_port', 4725)}"
        self._driver = webdriver.Remote(server_url, options=options)

        # Optimize interaction speed on hybrid / React Native / Flutter / native UIs
        try:
            self._driver.update_settings({
                "waitForIdleTimeout": 0,
                "waitForSelectorTimeout": 500,
                "actionAcknowledgmentTimeout": 200,
                "keyInjectionDelay": 0,
            })
        except Exception:
            pass
        time.sleep(1.0)
        return self._driver

    def quit_driver(self) -> None:
        if self._driver is not None:
            try:
                self._driver.quit()
            except Exception:
                pass
            finally:
                self._driver = None

    def is_alive(self) -> bool:
        if self._driver is None:
            return False
        try:
            _ = self._driver.current_package
            return True
        except Exception:
            return False
