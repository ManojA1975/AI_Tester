# -*- coding: utf-8 -*-
"""
test_types/integration/test_advanced_architecture_suite.py
Comprehensive verification suite exercising all 31 modules across the 5 architecture pillars:
INTELLIGENCE, VALIDATION, BUG DETECTION, MONITORING, and EXECUTION & RECOVERY.
"""

import sqlite3
import time
from decimal import Decimal
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from core.models import UIControl
from intelligence import (
    DependencyAnalyzer,
    EdgeCaseEngine,
    IntelligentTestGenerator,
    ScenarioEngine,
    StateManager,
    TestDataFactory,
)
from validation import (
    APIValidator,
    BusinessRuleValidator,
    CalculationValidator,
    CrossModuleValidator,
    DataIntegrityChecker,
    DatabaseValidator,
)
from bug_detection import (
    BugDetector,
    CrashAnalyzer,
    DuplicateBugDetector,
    ErrorClassifier,
    RegressionEngine,
    RootCauseAnalyzer,
)
from monitoring import (
    AccessibilityChecker,
    BatteryMonitor,
    MemoryProfiler,
    NetworkEvent,
    NetworkMonitor,
    PerformanceMonitor,
    VisualValidator,
)
from execution_recovery import (
    CircuitBreaker,
    CircuitBreakerOpenError,
    EvidenceManager,
    FailureRecovery,
    ParallelExecutor,
    RetryManager,
    TestHistoryStore,
    TestScheduler,
    WaitManager,
)


# ---------------------------------------------------------------------------
# 1. INTELLIGENCE PILLAR TESTS
# ---------------------------------------------------------------------------

def test_intelligence_data_factory_and_edge_cases(synthetic_app_model):
    factory = TestDataFactory(seed=101)
    amt_ctrl = UIControl(control_id="c1", screen_id="SCR-1", hint="Monthly Budget Amount", editable=True)
    bundle = factory.build_bundle(amt_ctrl)
    assert bundle.field_type == "amount"
    assert Decimal(bundle.valid) >= Decimal("1.00")
    assert "' OR '1'='1" in bundle.security

    redacted = TestDataFactory.redact_record({"user": "manoj", "api_key": "AIzaSecret12345", "otp": "4829"})
    assert "AIza" not in redacted["api_key"]
    assert redacted["otp"] == "******"

    edge_engine = EdgeCaseEngine(data_factory=factory)
    edges = edge_engine.generate_for_app(synthetic_app_model, max_cases=40)
    assert len(edges) > 0
    assert edges[0].risk_score >= edges[-1].risk_score


def test_intelligence_state_dependency_scenario_and_generator(synthetic_app_model):
    # StateManager snapshot, diff, drift, and checkpoint rollback
    sm = StateManager(app_model=synthetic_app_model)
    sm.set_expected_entity("Goal:Bike", {"target": 80000, "saved": 5000})
    s1 = sm.capture_snapshot(screen_id="SCR-001", screen_fingerprint="fp1")
    sm.save_checkpoint("before_edit")
    sm.set_expected_entity("Goal:Bike", {"target": 90000, "saved": 5000})
    s2 = sm.capture_snapshot(screen_id="SCR-002", screen_fingerprint="fp2")
    diff = StateManager.diff_snapshots(s1, s2)
    assert diff.screen_changed and "Goal:Bike" in diff.modified_entities

    drift = sm.detect_state_drift({"Goal:Bike": {"target": 80000, "saved": 5000}, "Ghost": 1})
    assert not drift["in_sync"]
    assert "Goal:Bike" in drift["mismatched_values"]
    assert "Ghost" in drift["unexpected_ghost_entities"]
    sm.rollback_to_checkpoint("before_edit")
    assert sm.snapshots[-1].entities["Goal:Bike"]["target"] == 80000

    # Pairwise combinatorial reduction
    pairs = ScenarioEngine.pairwise_combinations({"type": ["expense", "income"], "cat": ["Food", "Travel", "Bills"], "currency": ["INR", "USD"]})
    assert len(pairs) >= 6  # Covers all 2-way interactions cleanly

    # Tarjan SCC cycle detection + Kahn ordering + impact analysis
    dep = DependencyAnalyzer(app_model=synthetic_app_model)
    cycles = dep.find_strongly_connected_components({"A": ["B"], "B": ["A"], "C": []})
    assert len(cycles) == 1 and set(cycles[0]) == {"A", "B"}

    plan = IntelligentTestGenerator(synthetic_app_model, seed=7).generate_plan(max_edge_cases=10)
    assert plan.coverage_metrics["total_cases"] > 0
    assert plan.coverage_metrics["screen_coverage_pct"] == 100.0


# ---------------------------------------------------------------------------
# 2. VALIDATION PILLAR TESTS
# ---------------------------------------------------------------------------

def test_validation_api_db_and_calculations():
    api_val = APIValidator()
    schema = {
        "type": "object",
        "required": ["id", "balance"],
        "properties": {"id": {"type": "string"}, "balance": {"type": "number", "minimum": 0}},
    }
    ok_rep = api_val.validate_response(200, {"id": "U1", "balance": 1500.5}, latency_ms=120.0, schema=schema)
    assert ok_rep.passed

    drift_findings = api_val.detect_contract_drift({"id": "U1", "balance": 100}, {"id": "U1"})
    assert any(not f.passed and f.check == "contract_drift_removed_key" for f in drift_findings)

    # SQLite DB validator
    db = DatabaseValidator(":memory:")
    conn = db.connect()
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("CREATE TABLE users(id TEXT PRIMARY KEY, name TEXT NOT NULL)")
    conn.execute("CREATE TABLE txns(id TEXT PRIMARY KEY, user_id TEXT REFERENCES users(id), amount REAL)")
    conn.execute("INSERT INTO users VALUES ('u1', 'Manoj')")
    conn.execute("INSERT INTO txns VALUES ('t1', 'u1', 250.0)")
    conn.execute("INSERT INTO txns VALUES ('t2', 'u1', 250.0)")
    conn.commit()

    assert db.check_table_schema("txns", ["id", "user_id", "amount"]).passed
    assert db.check_foreign_keys().passed
    assert db.assert_row_exists("txns", {"user_id": "u1"}, min_count=2).passed
    assert not db.detect_duplicates("txns", ["user_id", "amount"]).passed
    db.close()

    # Exact Decimal Calculations (Indian notation + balance + budget + goal + split)
    assert CalculationValidator.to_decimal("1.5 lakhs") == Decimal("150000.00")
    assert CalculationValidator.verify_balance_equation("10000", ["50000"], ["₹250.50", "1,249.50"], "58500.00").passed
    bud_checks = CalculationValidator.verify_budget_utilization("30000", ["12000", "3000"], "15000", "15000")
    assert all(c.passed for c in bud_checks)
    goal = CalculationValidator.verify_goal_contribution("9900", ["500"], "10000", "10400")
    assert goal["passed"] and goal["overflow_amount"] == "400.00"
    assert CalculationValidator.verify_split_conservation("100.00", ["33.34", "33.33", "33.33"]).passed


def test_validation_rules_integrity_and_cross_module():
    br = BusinessRuleValidator()
    bad_ctx = {"cross_user_access_requested": True, "verified_admin": False, "access_granted": True}
    assert not br.evaluate(bad_ctx)["passed"]

    good_plan = {"goal_needed": 10000, "monthly_capacity": 0, "months": 6, "infeasibility_flagged": True}
    assert br.evaluate(good_plan)["passed"]

    records = [
        {"id": "1", "merchant": "Amazon", "amount": "500.00", "date": "2026-12-08"},
        {"id": "2", "merchant": "Amazon", "amount": "500.00", "date": "2026-12-08"},
    ]
    integrity = DataIntegrityChecker().audit_dataset(
        records, id_field="id", required_fields=("merchant", "amount"), semantic_dup_fields=("merchant", "amount", "date")
    )
    assert not integrity["passed"]
    assert any(v.check == "semantic_duplicate" for v in integrity["violations"])

    # Golden Rule cross-module reconciliation: stale cache & aggregate drift
    disc = CrossModuleValidator.reconcile_entity_mutation(
        entity_name="CapR2",
        before_ui={"limit": "10000"},
        after_ui={"limit": "15000"},
        claimed_by_chat={"limit": "10000"},
    )
    assert len(disc) == 1 and disc[0].discrepancy_type == "stale_data"

    agg = CrossModuleValidator.reconcile_dashboard_and_ledger(
        {"income": "5000", "expenses": "900"},
        [{"type": "income", "amount": "5000"}, {"type": "expense", "amount": "1200"}],
    )
    assert len(agg) == 1 and agg[0].discrepancy_type == "aggregate_drift"


# ---------------------------------------------------------------------------
# 3. BUG DETECTION PILLAR TESTS
# ---------------------------------------------------------------------------

def test_bug_detection_pipeline():
    logcat = (
        "12-08 16:00:01.100 E/AndroidRuntime( 4120): FATAL EXCEPTION: main\n"
        "12-08 16:00:01.100 E/AndroidRuntime( 4120): Process: com.kubynapp, PID: 4120\n"
        "12-08 16:00:01.100 E/AndroidRuntime( 4120): java.lang.NullPointerException: Attempt to invoke virtual method on null reference at 0x7abc1234\n"
        "12-08 16:00:01.100 E/AndroidRuntime( 4120): \tat com.kubynapp.GoalsActivity.onSave(GoalsActivity.kt:88)\n"
    )
    crash = CrashAnalyzer.analyze_logcat(logcat, target_package="com.kubynapp")
    assert crash.crashed and crash.crash_type == "JAVA_FATAL"
    assert "GoalsActivity" in crash.root_frame

    detector = BugDetector(similarity_threshold=0.65)
    b1 = detector.inspect_result(
        {"test_case_id": "GL_ADV_006", "status": "FAIL", "screen_id": "SCR-GOAL", "module": "Goals", "actual_result": "Stale Data: Chat quoted old limit 10000 instead of 15000."},
        logcat_text="",
    )
    b2 = detector.inspect_result(
        {"test_case_id": "GL_ADV_099", "status": "FAIL", "screen_id": "SCR-GOAL", "module": "Goals", "actual_result": "Stale Data: Chat quoted old limit 20000 instead of 25000."},
        logcat_text="",
    )
    assert b1 is not None and not b1.dedup.is_duplicate
    assert b2 is not None and b2.dedup.is_duplicate and b2.dedup.canonical_bug_id == b1.bug_id
    assert b1.root_cause.suspected_layer in ("UI_Render", "AI_Tool_Binding", "Client_State_Cache", "Backend_API")

    cls_res = ErrorClassifier.classify("Offline assistant blank response timed out after 30s")
    assert cls_res.category == "ENVIRONMENT_INFRA" and cls_res.is_retryable

    rca_stale = RootCauseAnalyzer.analyze("PRODUCT_BUG_LOGIC", "stale", discrepancies=CrossModuleValidator.reconcile_entity_mutation(
        "CapR2", {"limit": "10000"}, {"limit": "15000"}, {"limit": "10000"}
    ))
    assert rca_stale.suspected_layer == "Client_State_Cache"

    reg = RegressionEngine(allow_p0_regressions=0).compare_runs(
        [{"test_case_id": "T1", "status": "PASS", "priority": "P0"}, {"test_case_id": "T2", "status": "FAIL"}],
        [{"test_case_id": "T1", "status": "FAIL", "priority": "P0", "actual_result": "Broken"}, {"test_case_id": "T2", "status": "PASS"}],
    )
    assert not reg.release_gate_passed
    assert reg.summary_counts["NEW_REGRESSION"] == 1
    assert reg.summary_counts["FIXED_PROGRESSION"] == 1


# ---------------------------------------------------------------------------
# 4. MONITORING PILLAR TESTS
# ---------------------------------------------------------------------------

def test_monitoring_perf_mem_net_battery_a11y_visual(tmp_path: Path):
    perf = PerformanceMonitor(sla_ms=500.0)
    with perf.measure("fast_op"):
        time.sleep(0.01)
    assert perf.summarize()["sla_breaches"] == 0
    gfx = PerformanceMonitor.parse_gfxinfo("Total frames rendered: 120\nJanky frames: 6 (5.00%)\n95th percentile: 18ms")
    assert gfx.total_frames == 120 and gfx.p95_ms == 18.0

    mem = MemoryProfiler(leak_slope_threshold_kb=500.0)
    for step, kb in enumerate([100000, 104000, 108500, 113000]):
        mem.add_sample(MemoryProfiler.parse_meminfo(f"TOTAL PSS: {kb}\nNative Heap 40000", label=f"step_{step}"))
    leak = mem.analyze_leaks()
    assert leak.suspected_leak and leak.slope_kb_per_sample > 3000.0

    net = NetworkMonitor(slow_threshold_ms=500.0)
    net.record(NetworkEvent("GET", "http://api.insecure.example/v1/tx", 200, 120.0))
    net.record(NetworkEvent("POST", "https://api.kubyn.example/v1/goal", 500, 750.0))
    net_sum = net.summarize()
    assert len(net_sum["cleartext_violations"]) == 1
    assert net_sum["server_error_count"] == 1

    bat = BatteryMonitor(max_temp_c=40.0)
    bat.add_sample(BatteryMonitor.parse_dumpsys_battery("level: 85\ntemperature: 320", timestamp=1000.0))
    bat.add_sample(BatteryMonitor.parse_dumpsys_battery("level: 84\ntemperature: 430", timestamp=1060.0))
    assert not bat.analyze()["healthy"]

    a11y = AccessibilityChecker(min_touch_px=44).check_controls([
        UIControl(control_id="bad_btn", screen_id="S1", clickable=True, bounds="[10,10][30,30]", width=20, height=20),
    ])
    assert not a11y["passed"] and a11y["issue_count"] >= 2

    # Visual diffing with Pillow + ignore box masking status bar
    base_img = tmp_path / "base.png"
    cur_img = tmp_path / "cur.png"
    diff_img = tmp_path / "diff.png"
    im1 = Image.new("RGB", (100, 100), (255, 255, 255))
    im2 = Image.new("RGB", (100, 100), (255, 255, 255))
    ImageDraw.Draw(im2).rectangle((0, 0, 100, 15), fill=(0, 0, 0))  # Clock bar changed
    im1.save(base_img)
    im2.save(cur_img)

    vv = VisualValidator(max_diff_pct=0.5)
    assert not vv.compare_screenshots(base_img, cur_img).matched
    assert vv.compare_screenshots(base_img, cur_img, ignore_boxes=[(0, 0, 100, 15)], diff_output_path=diff_img).matched
    assert diff_img.exists()


# ---------------------------------------------------------------------------
# 5. EXECUTION & RECOVERY PILLAR TESTS
# ---------------------------------------------------------------------------

def test_execution_and_recovery_end_to_end(tmp_path: Path):
    # Retry + Circuit Breaker
    cb = CircuitBreaker(failure_threshold=2, recovery_timeout_sec=10.0)
    rm = RetryManager(max_retries=1, base_delay_sec=0.0, jitter_ratio=0.0, circuit_breaker=cb, sleep_fn=lambda _: None)
    with pytest.raises(RuntimeError):
        rm.run(lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    assert cb.state == "OPEN"
    with pytest.raises(CircuitBreakerOpenError):
        rm.run(lambda: "ok")

    # WaitManager UI quiescence
    states = iter(["<xml>loading</xml>", "<xml>ready</xml>", "<xml>ready</xml>"])
    wm = WaitManager(default_timeout_sec=2.0, initial_poll_sec=0.01)
    wo = wm.wait_for_ui_idle(lambda: next(states, "<xml>ready</xml>"), quiet_polls=2, poll_sec=0.01)
    assert wo.satisfied

    # FailureRecovery tier-1 overlay dismiss using lightweight driver stub
    class _OverlayDriver:
        def __init__(self):
            self.backed = False
            self.page_source = '<hierarchy><node package="com.android.systemui" /></hierarchy>'
        def back(self):
            self.backed = True
            self.page_source = '<hierarchy><node package="com.kubynapp" /></hierarchy>'

    drv = _OverlayDriver()
    fr = FailureRecovery(driver=drv, package_name="com.kubynapp")
    assert fr.recover(verify_fn=lambda: "com.kubynapp" in drv.page_source)
    assert drv.backed

    # TestHistoryStore + TestScheduler + ParallelExecutor
    hist = TestHistoryStore(":memory:")
    hist.record_run("r1", [{"test_case_id": "TC-FLAKY", "status": "PASS", "duration_sec": 0.02}])
    hist.record_run("r2", [{"test_case_id": "TC-FLAKY", "status": "FAIL", "duration_sec": 0.02}])
    hist.record_run("r3", [{"test_case_id": "TC-FLAKY", "status": "PASS", "duration_sec": 0.02}])
    assert hist.get_test_health("TC-FLAKY").flakiness_score == 1.0

    cases = [
        {"Test Case ID": "TC-AUTH", "Priority": "P0", "provides": ["session"], "estimated_sec": 0.02},
        {"Test Case ID": "TC-FLAKY", "Priority": "P1", "requires": ["session"], "estimated_sec": 0.02},
        {"Test Case ID": "TC-OTHER", "Priority": "P2", "estimated_sec": 0.02},
    ]
    batch = TestScheduler(history_store=hist).schedule(cases, device_serials=("devA", "devB"))
    assert batch.ordered_cases[0]["Test Case ID"] == "TC-AUTH"

    par = ParallelExecutor(max_workers=2).execute_sharded(
        batch.device_shards,
        lambda dev, tc: {"test_case_id": tc["Test Case ID"], "status": "PASS"},
    )
    assert par.completed_tasks == 3 and par.failed_tasks == 0
    hist.close()

    # EvidenceManager manifest & zero-missing-files verification
    em = EvidenceManager(tmp_path / "ev")
    art = em.save_text_artifact("TC-AUTH", "xml", "<hierarchy/>", ext="xml")
    manifest = em.save_manifest()
    assert manifest.exists()
    audit = EvidenceManager.verify_referenced_files([{"xml_path": art.path}])
    assert audit["all_valid"] and audit["missing_count"] == 0
