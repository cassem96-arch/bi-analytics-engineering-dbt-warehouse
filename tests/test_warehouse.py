"""Automated pytest suite for dbt-style Analytics Engineering Warehouse."""

from pathlib import Path
import json
import duckdb
import pytest

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "outputs" / "analytics_warehouse.duckdb"


@pytest.fixture(scope="module")
def con():
    assert DB_PATH.exists(), "Run python src/run_models.py before pytest"
    c = duckdb.connect(str(DB_PATH), read_only=True)
    yield c
    c.close()


def test_all_schema_yml_contracts_pass():
    dq = json.loads((ROOT / "outputs" / "dq_report.json").read_text())
    assert dq["total_checks"] >= 15
    assert dq["failed"] == 0
    assert dq["pass_rate_pct"] == 100.0


def test_member_deduplication(con):
    stg_count = con.execute("SELECT COUNT(*) FROM stg_members").fetchone()[0]
    dim_count = con.execute("SELECT COUNT(*), COUNT(DISTINCT member_id) FROM dim_members").fetchone()
    assert stg_count == dim_count[0] == dim_count[1] == 6500


def test_zero_orphan_keys(con):
    orphan_members = con.execute("SELECT COUNT(*) FROM fct_benefit_utilization f LEFT JOIN dim_members m ON f.member_id = m.member_id WHERE m.member_id IS NULL").fetchone()[0]
    orphan_employers = con.execute("SELECT COUNT(*) FROM fct_benefit_utilization f LEFT JOIN dim_employers e ON f.employer_id = e.employer_id WHERE e.employer_id IS NULL").fetchone()[0]
    assert orphan_members == 0
    assert orphan_employers == 0


def test_reimbursed_metric_reconciliation(con):
    fct_sum = con.execute("SELECT ROUND(SUM(reimbursed_amount), 2) FROM fct_benefit_utilization").fetchone()[0]
    mart_sum = con.execute("SELECT ROUND(SUM(total_reimbursed), 2) FROM mart_executive_kpis").fetchone()[0]
    emp_sum = con.execute("SELECT ROUND(SUM(total_reimbursed), 2) FROM dim_employers").fetchone()[0]
    assert abs(fct_sum - mart_sum) < 0.01
    assert abs(fct_sum - emp_sum) < 0.01


def test_artifacts_exist():
    for fname in [
        "assets/cohort_utilization.png",
        "assets/employer_tier_adoption.png",
        "assets/cost_per_engaged_member.png",
        "assets/dq_checks_summary.png",
        "outputs/dq_report.json",
        "outputs/summary.json",
        "docs/index.html",
    ]:
        p = ROOT / fname
        assert p.exists() and p.stat().st_size > 400, f"Missing or empty: {fname}"
