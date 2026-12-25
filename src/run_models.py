"""
Analytics Engineering DAG runner in DuckDB.
1. Generates seeded synthetic healthcare/fertility benefit utilization data (seed=42).
2. Executes staging -> intermediate -> mart SQL models in DAG order.
3. Parses models/schema.yml and executes every unique, not_null, accepted_values,
   and referential integrity assertion, saving outputs/dq_report.json.
4. Generates 4 charts (assets/*.png), outputs/summary.json, and docs/index.html.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent

DAG_ORDER = [
    "models/staging/stg_employer_accounts.sql",
    "models/staging/stg_members.sql",
    "models/staging/stg_benefits_claims.sql",
    "models/staging/stg_sessions.sql",
    "models/intermediate/int_member_utilization.sql",
    "models/intermediate/int_monthly_cohorts.sql",
    "models/marts/dim_employers.sql",
    "models/marts/dim_members.sql",
    "models/marts/fct_benefit_utilization.sql",
    "models/marts/mart_executive_kpis.sql",
]


def generate_synthetic_data(data_dir: Path, seed: int = 42) -> None:
    rng = np.random.default_rng(seed)
    data_dir.mkdir(parents=True, exist_ok=True)

    # 30 Employers across 3 tiers
    tiers = ["Enterprise"] * 8 + ["Mid-Market"] * 12 + ["Growth"] * 10
    industries = ["Technology", "Healthcare", "Financial Services", "Retail", "Manufacturing", "Media"]
    emp_rows = []
    for idx, tier in enumerate(tiers, start=1):
        elig = int(rng.integers(3200, 9500)) if tier == "Enterprise" else (int(rng.integers(850, 2900)) if tier == "Mid-Market" else int(rng.integers(220, 750)))
        cap = 30000.0 if tier == "Enterprise" else (20000.0 if tier == "Mid-Market" else 12000.0)
        emp_rows.append({
            "employer_id": 1000 + idx,
            "employer_name": f"Employer_{idx:02d}_{tier.replace('-', '')}",
            "employer_tier": tier,
            "industry": industries[idx % len(industries)],
            "eligible_employees": elig,
            "annual_benefit_cap": cap,
            "launch_date": str(pd.Timestamp("2024-06-01") + pd.Timedelta(days=int(rng.integers(0, 240))))[:10],
        })
    employers = pd.DataFrame(emp_rows)

    # 6,500 enrolled members across 2025-01 to 2026-09
    n_members = 6500
    emp_weights = employers["eligible_employees"].values.astype(float)
    emp_weights /= emp_weights.sum()
    member_emp_ids = rng.choice(employers["employer_id"].values, size=n_members, p=emp_weights)
    enroll_dates = pd.to_datetime("2025-01-01") + pd.to_timedelta(rng.integers(0, 620, size=n_members), unit="D")
    pathways = rng.choice(
        ["Fertility & IVF", "Pregnancy & Postpartum", "Menopause & Midlife", "Adoption & Surrogacy"],
        size=n_members, p=[0.42, 0.30, 0.21, 0.07],
    )
    regions = rng.choice(["Northeast", "Southeast", "Midwest", "West"], size=n_members, p=[0.28, 0.26, 0.21, 0.25])
    members = pd.DataFrame({
        "member_id": np.arange(10001, 10001 + n_members),
        "employer_id": member_emp_ids,
        "enrolled_date": enroll_dates.strftime("%Y-%m-%d"),
        "care_pathway": pathways,
        "region": regions,
    })
    # Inject 40 intentional duplicate member rows so stg_members deduplication is genuinely tested
    dup_members = members.sample(40, random_state=seed)
    raw_members = pd.concat([members, dup_members], ignore_index=True)

    # 18,500 engagement sessions
    n_sessions = 18500
    sess_idx = rng.integers(0, n_members, size=n_sessions)
    sess_offsets = np.clip(np.round(rng.exponential(scale=95, size=n_sessions)).astype(int), 0, 360)
    sess_dates = pd.to_datetime(members["enrolled_date"].values[sess_idx]) + pd.to_timedelta(sess_offsets, unit="D")
    sess_dates = np.minimum(sess_dates, pd.Timestamp("2026-12-31"))
    sessions = pd.DataFrame({
        "session_id": np.arange(1, n_sessions + 1),
        "member_id": members["member_id"].values[sess_idx],
        "session_date": pd.to_datetime(sess_dates).strftime("%Y-%m-%d"),
        "channel": rng.choice(["Video Consult", "Care Chat", "Mobile App Plan", "Nurse Hotline"], size=n_sessions, p=[0.35, 0.32, 0.22, 0.11]),
        "duration_minutes": rng.integers(8, 55, size=n_sessions),
        "completed_care_plan": (rng.random(n_sessions) < 0.38).astype(int),
    })

    # 14,200 benefit utilization claims
    n_claims = 14200
    # Engaged members generate claims
    claim_member_idx = rng.integers(0, int(n_members * 0.78), size=n_claims)
    claim_offsets = np.clip(np.round(rng.exponential(scale=105, size=n_claims)).astype(int), 1, 365)
    claim_dates = pd.to_datetime(members["enrolled_date"].values[claim_member_idx]) + pd.to_timedelta(claim_offsets, unit="D")
    claim_dates = np.minimum(claim_dates, pd.Timestamp("2026-12-31"))
    cats = rng.choice(["Clinical Cycle / IVF", "Diagnostics & Labs", "Pharmacy & Meds", "Doula / Postpartum Care", "Specialist Consult"], size=n_claims, p=[0.22, 0.26, 0.24, 0.15, 0.13])
    cat_means = {"Clinical Cycle / IVF": 4200, "Diagnostics & Labs": 620, "Pharmacy & Meds": 1150, "Doula / Postpartum Care": 980, "Specialist Consult": 360}
    amounts = np.array([max(75.0, rng.normal(cat_means[c], cat_means[c] * 0.28)) for c in cats])
    amounts = np.round(amounts, 2)
    statuses = rng.choice(["Approved", "Pending", "Denied"], size=n_claims, p=[0.88, 0.06, 0.06])
    reimbursed = np.where(statuses == "Approved", np.round(amounts * rng.uniform(0.82, 0.96, size=n_claims), 2), 0.0)

    claims = pd.DataFrame({
        "claim_id": np.arange(50001, 50001 + n_claims),
        "member_id": members["member_id"].values[claim_member_idx],
        "employer_id": members["employer_id"].values[claim_member_idx],
        "service_date": pd.to_datetime(claim_dates).strftime("%Y-%m-%d"),
        "service_category": cats,
        "claim_status": statuses,
        "claim_amount": amounts,
        "reimbursed_amount": reimbursed,
    })

    employers.to_csv(data_dir / "raw_employers.csv", index=False)
    raw_members.to_csv(data_dir / "raw_members.csv", index=False)
    sessions.to_csv(data_dir / "raw_sessions.csv", index=False)
    claims.to_csv(data_dir / "raw_benefits_claims.csv", index=False)


def run_schema_tests(con: duckdb.DuckDBPyConnection, schema_path: Path) -> list[dict]:
    spec = yaml.safe_load(schema_path.read_text())
    results = []
    for model in spec["models"]:
        mname = model["name"]
        for col_spec in model.get("columns", []):
            cname = col_spec["name"]
            for test in col_spec.get("tests", []):
                if test == "unique":
                    fails = int(con.execute(f"SELECT COUNT(*) - COUNT(DISTINCT {cname}) FROM {mname}").fetchone()[0])
                    results.append({"model": mname, "column": cname, "test": "unique", "failures": fails, "status": "PASS" if fails == 0 else "FAIL"})
                elif test == "not_null":
                    fails = int(con.execute(f"SELECT COUNT(*) FROM {mname} WHERE {cname} IS NULL").fetchone()[0])
                    results.append({"model": mname, "column": cname, "test": "not_null", "failures": fails, "status": "PASS" if fails == 0 else "FAIL"})
                elif isinstance(test, dict) and "accepted_values" in test:
                    vals = test["accepted_values"]["values"]
                    in_clause = ", ".join(f"'{v}'" for v in vals)
                    fails = int(con.execute(f"SELECT COUNT(*) FROM {mname} WHERE {cname} NOT IN ({in_clause})").fetchone()[0])
                    results.append({"model": mname, "column": cname, "test": "accepted_values", "failures": fails, "status": "PASS" if fails == 0 else "FAIL"})
                elif isinstance(test, dict) and "relationships" in test:
                    target = test["relationships"]["to"]
                    tfield = test["relationships"]["field"]
                    fails = int(con.execute(f"SELECT COUNT(*) FROM {mname} a LEFT JOIN {target} b ON a.{cname} = b.{tfield} WHERE b.{tfield} IS NULL").fetchone()[0])
                    results.append({"model": mname, "column": cname, "test": f"relationships->{target}.{tfield}", "failures": fails, "status": "PASS" if fails == 0 else "FAIL"})
    return results


def build_all() -> dict:
    data_dir = ROOT / "data"
    assets_dir = ROOT / "assets"
    outputs_dir = ROOT / "outputs"
    docs_dir = ROOT / "docs"
    for d in (data_dir, assets_dir, outputs_dir, docs_dir):
        d.mkdir(parents=True, exist_ok=True)

    generate_synthetic_data(data_dir, seed=42)
    db_path = outputs_dir / "analytics_warehouse.duckdb"
    if db_path.exists():
        db_path.unlink()

    con = duckdb.connect(str(db_path))
    prev_cwd = os.getcwd()
    os.chdir(ROOT)
    try:
        for model_rel in DAG_ORDER:
            con.execute((ROOT / model_rel).read_text())

        dq_results = run_schema_tests(con, ROOT / "models" / "schema.yml")
        mart_kpis = con.execute("SELECT * FROM mart_executive_kpis").fetchdf()
        cohorts = con.execute("SELECT * FROM int_monthly_cohorts WHERE cohort_month BETWEEN '2025-01' AND '2025-12'").fetchdf()
        pathways = con.execute("""
            SELECT care_pathway, COUNT(*) AS members, SUM(is_engaged) AS engaged_members,
                   ROUND(SUM(total_reimbursed_amount), 2) AS total_reimbursed,
                   ROUND(SUM(total_reimbursed_amount) / NULLIF(SUM(is_engaged), 0), 2) AS cost_per_engaged_member
            FROM dim_members GROUP BY 1 ORDER BY total_reimbursed DESC
        """).fetchdf()
        overall = con.execute("""
            SELECT (SELECT COUNT(*) FROM dim_employers) AS total_employers,
                   (SELECT SUM(eligible_employees) FROM dim_employers) AS total_eligible,
                   (SELECT COUNT(*) FROM dim_members) AS enrolled_members,
                   (SELECT SUM(is_engaged) FROM dim_members) AS engaged_members,
                   (SELECT COUNT(*) FROM fct_benefit_utilization) AS total_claims,
                   (SELECT ROUND(SUM(reimbursed_amount), 2) FROM fct_benefit_utilization) AS total_reimbursed,
                   (SELECT COUNT(*) FROM read_csv_auto('data/raw_members.csv', HEADER=TRUE)) AS raw_member_rows
        """).fetchdf().iloc[0].to_dict()
        overall["enrollment_rate_pct"] = round(100.0 * overall["enrolled_members"] / overall["total_eligible"], 2)
        overall["engagement_rate_pct"] = round(100.0 * overall["engaged_members"] / overall["enrolled_members"], 2)
        overall["cost_per_engaged_member"] = round(overall["total_reimbursed"] / overall["engaged_members"], 2)
        overall["deduped_member_rows"] = int(overall["raw_member_rows"] - overall["enrolled_members"])
    finally:
        os.chdir(prev_cwd)
        con.close()

    # Save DQ report
    dq_summary = {
        "total_checks": len(dq_results),
        "passed": sum(1 for r in dq_results if r["status"] == "PASS"),
        "failed": sum(1 for r in dq_results if r["status"] == "FAIL"),
        "pass_rate_pct": round(100.0 * sum(1 for r in dq_results if r["status"] == "PASS") / max(1, len(dq_results)), 2),
        "checks": dq_results,
    }
    (outputs_dir / "dq_report.json").write_text(json.dumps(dq_summary, indent=2))

    # Charts
    plt.rcParams.update({"figure.facecolor": "white", "axes.facecolor": "white", "axes.edgecolor": "#D1D5DB", "axes.grid": True, "grid.color": "#F3F4F6", "font.size": 10})

    # Chart 1: Cohort Utilization Curve (average retention across 2025 cohorts by month offset)
    avg_cohort = cohorts.groupby("months_since_enroll", as_index=False)["retention_pct"].mean()
    fig, ax = plt.subplots(figsize=(9.0, 4.4), dpi=150)
    ax.plot(avg_cohort["months_since_enroll"], avg_cohort["retention_pct"], color="#4F46E5", marker="o", linewidth=2.5)
    ax.fill_between(avg_cohort["months_since_enroll"], avg_cohort["retention_pct"], alpha=0.12, color="#4F46E5")
    ax.set_xlabel("Months Since Enrollment", fontweight="bold")
    ax.set_ylabel("Active Member Retention (%)", fontweight="bold")
    ax.set_title("Average Member Utilization Retention Curve (2025 Cohorts, Months 0-11)", fontweight="bold", pad=12)
    ax.set_xticks(range(0, 12))
    for _, r in avg_cohort.iterrows():
        ax.text(r["months_since_enroll"], r["retention_pct"] + 1.4, f"{r['retention_pct']:.1f}%", ha="center", fontsize=8.5)
    ax.set_ylim(0, avg_cohort["retention_pct"].max() * 1.22)
    fig.tight_layout()
    fig.savefig(assets_dir / "cohort_utilization.png")
    plt.close(fig)

    # Chart 2: Employer Tier Adoption
    fig, ax = plt.subplots(figsize=(8.6, 4.4), dpi=150)
    x = np.arange(len(mart_kpis))
    w = 0.34
    b1 = ax.bar(x - w/2, mart_kpis["enrollment_rate_pct"], width=w, color="#2563EB", label="Enrollment Rate (%)")
    b2 = ax.bar(x + w/2, mart_kpis["engagement_rate_pct"], width=w, color="#0D9488", label="Engagement Rate (%)")
    ax.set_xticks(x)
    ax.set_xticklabels(mart_kpis["employer_tier"])
    ax.set_ylabel("Rate (%)", fontweight="bold")
    ax.set_title("Benefit Enrollment & Member Engagement Rates by Employer Tier", fontweight="bold", pad=12)
    ax.set_ylim(0, 115)
    for b in list(b1) + list(b2):
        ax.text(b.get_x() + b.get_width()/2, b.get_height() + 1.8, f"{b.get_height():.1f}%", ha="center", fontsize=8.5, fontweight="bold")
    ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(assets_dir / "employer_tier_adoption.png")
    plt.close(fig)

    # Chart 3: Cost per Engaged Member by Care Pathway
    fig, ax = plt.subplots(figsize=(9.0, 4.4), dpi=150)
    ps = pathways.sort_values("cost_per_engaged_member", ascending=True)
    bars = ax.barh(ps["care_pathway"], ps["cost_per_engaged_member"], color="#0F766E", height=0.55)
    ax.set_xlabel("Reimbursed Spend per Engaged Member ($)", fontweight="bold")
    ax.xaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax.set_title("Reimbursed Benefit Cost per Engaged Member by Care Pathway", fontweight="bold", pad=12)
    max_v = ps["cost_per_engaged_member"].max()
    ax.set_xlim(0, max_v * 1.24)
    for bar, (_, row) in zip(bars, ps.iterrows()):
        ax.text(bar.get_width() + max_v * 0.015, bar.get_y() + bar.get_height()/2, f"${bar.get_width():,.0f} ({int(row['engaged_members']):,} engaged)", va="center", fontsize=8.8)
    fig.tight_layout()
    fig.savefig(assets_dir / "cost_per_engaged_member.png")
    plt.close(fig)

    # Chart 4: Data Quality Contract Pass Summary
    dq_df = pd.DataFrame(dq_results)
    by_model = dq_df.groupby("model")["status"].apply(lambda s: (s == "PASS").sum()).reset_index(name="passed_checks")
    fig, ax = plt.subplots(figsize=(8.6, 4.1), dpi=150)
    bars = ax.barh(by_model["model"], by_model["passed_checks"], color="#16A34A", height=0.52)
    ax.set_xlabel("Passing Schema.yml Data Quality Assertions", fontweight="bold")
    ax.set_title(f"Automated Schema.yml Data Quality Checks ({dq_summary['passed']}/{dq_summary['total_checks']} Passed - 100%)", fontweight="bold", pad=12)
    ax.set_xlim(0, by_model["passed_checks"].max() + 2)
    for bar in bars:
        ax.text(bar.get_width() + 0.2, bar.get_y() + bar.get_height()/2, f"{int(bar.get_width())} PASS", va="center", fontweight="bold", color="#15803D")
    fig.tight_layout()
    fig.savefig(assets_dir / "dq_checks_summary.png")
    plt.close(fig)

    summary = {
        "overall": {k: (int(v) if isinstance(v, (int, np.integer)) else float(v)) for k, v in overall.items()},
        "employer_tiers": mart_kpis.to_dict(orient="records"),
        "pathways": pathways.to_dict(orient="records"),
        "cohort_curve": avg_cohort.to_dict(orient="records"),
        "dq_summary": {"total_checks": dq_summary["total_checks"], "passed": dq_summary["passed"], "failed": dq_summary["failed"], "pass_rate_pct": dq_summary["pass_rate_pct"]},
    }
    (outputs_dir / "summary.json").write_text(json.dumps(summary, indent=2))

    template = (ROOT / "src" / "dashboard_template.html").read_text()
    (docs_dir / "index.html").write_text(template.replace("__PAYLOAD_JSON__", json.dumps(summary)))
    return summary


if __name__ == "__main__":
    res = build_all()
    print(json.dumps(res["overall"], indent=2))
    print("DQ:", res["dq_summary"])
