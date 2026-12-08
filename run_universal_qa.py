# -*- coding: utf-8 -*-
"""
run_universal_qa.py
Universal AI-Powered Mobile App Testing Automation Framework CLI.
Accepts any Android package name, installs/launches the app, explores screens
and navigation graphs autonomously, interactively collects required user inputs
(mobile, OTP, PIN, password, permissions), generates dynamic multi-type test cases,
executes them on a physical device/emulator, and produces Excel, Markdown & JSON reports.
"""

import argparse
import json
import sys
from pathlib import Path

from core.device_manager import DeviceManager
from core.driver_manager import DriverManager
from core.input_collector import InteractiveInputCollector
from core.test_orchestrator import TestOrchestrator


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Universal AI-Powered Android Mobile App Testing Automation Framework"
    )
    parser.add_argument(
        "--package", "-p",
        type=str,
        default="",
        help="Target Android app package name (e.g. com.example.app). Prompts interactively if omitted.",
    )
    parser.add_argument(
        "--apk",
        type=str,
        default="",
        help="Optional local APK path to install if the app is not yet installed on device.",
    )
    parser.add_argument(
        "--serial", "-s",
        type=str,
        default="auto",
        help="ADB device serial UDID (default: auto-detect connected physical/emulator device).",
    )
    parser.add_argument(
        "--mode", "-m",
        choices=["explore", "plan", "full"],
        default="full",
        help="Pipeline mode: explore only, explore+plan, or full end-to-end execution (default: full).",
    )
    parser.add_argument(
        "--max-screens",
        type=int,
        default=20,
        help="Maximum unique screens to explore during autonomous discovery (default: 20).",
    )
    parser.add_argument(
        "--max-depth",
        type=int,
        default=4,
        help="Maximum navigation depth from root screen (default: 4).",
    )
    parser.add_argument(
        "--inputs",
        type=str,
        default="",
        help="Optional JSON file containing pre-supplied user inputs (mobile, pin, password, etc.).",
    )
    parser.add_argument(
        "--non-interactive",
        action="store_true",
        help="Fail immediately rather than waiting on stdin when live input (e.g. OTP) is required.",
    )
    parser.add_argument(
        "--ai-provider",
        choices=["auto", "gemini", "openai", "local"],
        default="auto",
        help="AI reasoning backend (default: auto).",
    )
    parser.add_argument(
        "--model-file",
        type=str,
        default="",
        help="Skip live discovery and reuse an existing discovery_model.json.",
    )
    parser.add_argument(
        "--test-types",
        type=str,
        default="",
        help="Comma-separated test types to run (e.g. Functional,Negative,Security,Accessibility).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    package_name = args.package.strip()
    if not package_name:
        if args.non_interactive:
            print("[ERROR] --package is required in --non-interactive mode.", file=sys.stderr)
            return 2
        package_name = input("Enter Android target package name (e.g. com.example.app): ").strip()
        if not package_name:
            print("[ERROR] Package name cannot be empty.", file=sys.stderr)
            return 2

    devices = DeviceManager.list_connected_devices()
    print(f"[DeviceCheck] Connected ADB devices: {devices}")

    apk_path = Path(args.apk) if args.apk else None
    inputs_path = Path(args.inputs) if args.inputs else None
    collector = InteractiveInputCollector.from_json_file(inputs_path, interactive=not args.non_interactive)

    driver_mgr = DriverManager.get_instance()
    if not args.model_file and not driver_mgr.is_appium_reachable():
        print("[WARNING] Appium server is not reachable at configured host/port (default http://127.0.0.1:4725).")
        print("          Start Appium before live device execution: appium --port 4725 --address 127.0.0.1")

    test_types = [t.strip() for t in args.test_types.split(",") if t.strip()] if args.test_types else None
    model_path = Path(args.model_file) if args.model_file else None

    orchestrator = TestOrchestrator(
        package_name=package_name,
        serial=args.serial,
        apk_path=apk_path,
        input_collector=collector,
        ai_provider=args.ai_provider,
    )

    summary = orchestrator.run_full_pipeline(
        mode=args.mode,
        max_screens=args.max_screens,
        max_depth=args.max_depth,
        test_types_filter=test_types,
        existing_model_path=model_path,
    )
    print("\n=== UNIVERSAL QA EXECUTION SUMMARY ===")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
