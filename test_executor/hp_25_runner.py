"""Live-device runner for the 25 High-Priority Negative AI Chat test cases (HP-001..HP-025)."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from test_executor.adv_25_runner import Adv25Runner


class HP25Runner(Adv25Runner):
    def __init__(self, package_name: str = "com.kubynapp", serial: str = "8e1c801", pin: str = "123123") -> None:
        super().__init__(package_name=package_name, serial=serial, pin=pin)
        self.evidence_dir = PROJECT_ROOT / "evidence" / package_name / "ai_chat_hp_25"
        (self.evidence_dir / "screenshots").mkdir(parents=True, exist_ok=True)
        (self.evidence_dir / "xml").mkdir(parents=True, exist_ok=True)


def main() -> None:
    cases: List[Dict[str, Any]] = json.loads(
        (PROJECT_ROOT / "test_data/ai_chat_hp_25_cases.json").read_text(encoding="utf-8")
    )
    out_json = PROJECT_ROOT / "reports/execution/kubyn_ai_chat_hp_25_raw.json"
    exec_cases = [c for c in cases if not c.get("requires_empty_account")]
    runner = HP25Runner(serial="8e1c801", pin="123123")
    runner.run_all_adv(exec_cases, out_json)
    print(f"HP 25 LIVE CAPTURE COMPLETE ({len(exec_cases)} executed, {len(cases)-len(exec_cases)} precondition-blocked).", flush=True)


if __name__ == "__main__":
    main()
