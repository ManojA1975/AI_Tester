# Universal AI-Powered Mobile App Testing Automation Framework

An app-independent, intelligent Android mobile test automation framework built with **Python, Appium, UiAutomator2, ADB, and pytest**.

Provide **any Android package name** (and optional `.apk` if not yet installed), and the framework automatically:
1. Detects connected physical Android devices or emulators via ADB.
2. Installs/verifies the app and resolves its launcher `MainActivity`.
3. Launches Appium/UiAutomator2 and autonomously explores screens, widgets, and navigation graphs.
4. Detects runtime permissions and authentication/form gates (`mobile`, `OTP`, `PIN`, `password`, `email`), interactively collecting user inputs and reusing them cleanly (while masking sensitive fields in logs/reports).
5. Analyzes discovered screens via Hybrid AI Reasoning (Gemini / OpenAI if configured, or deterministic Local Semantic Engine).
6. Dynamically generates multi-type test plans (Functional, Negative, UI, Integration, Security, Accessibility, Regression).
7. Executes step-by-step tests on the real device with fresh XML & screenshot evidence and safety guardrails.
8. Produces multi-sheet Excel reports, Markdown execution & defect reports, and machine-readable JSON summaries.

---

## Project Architecture

```
Kubyn_2.0/
├── run_universal_qa.py               # Unified CLI entrypoint (--package <pkg>)
├── config/device_config.yaml         # App-agnostic device, Appium, AI & safety settings
├── app/                              # Optional folder for target .apk binaries
├── test_data/inputs.example.json     # Optional pre-seeded user input template (no PII stored)
│
├── core/
│   ├── models.py                     # Canonical AppModel, ScreenNode, UIControl, NavigationEdge
│   ├── device_manager.py             # ADB auto-detect, APK install, activity resolution, input/screencap
│   ├── driver_manager.py             # Dynamic Appium + UiAutomator2 session lifecycle
│   ├── self_locator.py               # Dynamic-First, Learned-Bounds-Fallback locator & XML parser
│   ├── action_executor.py            # Taps, text, numeric keypads, OS permissions, scroll/back
│   ├── assertion_engine.py           # UI, crash/ANR, touch target, accessibility & navigation assertions
│   ├── input_collector.py            # Interactive user input detector/prompter + PII redaction
│   ├── ai_reasoner.py                # Hybrid AI (Gemini / OpenAI / Local Semantic Engine)
│   ├── navigation_planner.py         # BFS shortest-path screen graph navigation
│   ├── app_explorer.py               # Autonomous universal app explorer
│   └── test_orchestrator.py          # End-to-end 5-component pipeline orchestrator
│
├── test_case_writer/
│   ├── requirement_analyzer.py       # Dynamic requirement extraction from AppModel
│   ├── scenario_generator.py         # Multi-discipline scenario synthesis
│   ├── test_case_generator.py        # Executable TestCase synthesis
│   └── excel_writer.py               # Multi-sheet styled Test Plan workbook writer
│
├── test_executor/
│   ├── execution_engine.py           # Graph-guided real-device & mock step executor
│   ├── test_runner.py                # Suite dispatcher & defect logger
│   ├── retry_manager.py              # Backoff & self-healing recovery
│   └── result_validator.py           # Strict PASS / FAIL / BLOCKED / NOT VERIFIED taxonomy
│
├── test_types/                       # 10 Universal Pytest Verification Suites
├── reports/report_generator.py       # Multi-sheet Excel, Markdown & JSON report generator
└── evidence/                         # Fresh runtime screenshots, XML dumps & execution logs
```

---

## Quick Start

### 1. Run Full End-to-End Automation for Any Android App
```bash
python run_universal_qa.py --package com.example.targetapp
```

### 2. Install an APK Automatically & Explore + Execute
```bash
python run_universal_qa.py --package com.example.targetapp --apk app/target.apk
```

### 3. Supply Non-Secret / Session Defaults via JSON (OTP still prompted live when encountered)
```bash
python run_universal_qa.py --package com.example.targetapp --inputs my_inputs.json
```

### 4. Run Offline Framework Verification Tests
```bash
pytest
```
