# BI Analytics Engineering Warehouse (dbt-Style SQL DAG + DuckDB)

**[Live Interactive Warehouse Dashboard (GitHub Pages)](https://cassem96-arch.github.io/bi-analytics-engineering-dbt-warehouse/)**

This project shows how I structure a layered SQL warehouse from raw ingestion to tested executive marts. It follows the standard dbt folder layout (`staging -> intermediate -> marts`) with column-level data contracts defined in `models/schema.yml`, executed end to end in DuckDB and validated with `pytest`.

> **Data Note:** All employer, member, session, and benefit utilization records are reproducible synthetic data (`seed=42`) generated in `src/run_models.py` to model healthcare/fertility-benefit analytics workflows without exposing real member or employer data.

## Headline Numbers (Verified from `outputs/summary.json`)

| Metric | Verified Result |
| --- | ---: |
| Employer Accounts | 30 (8 Enterprise, 12 Mid-Market, 10 Growth) |
| Eligible Employees | 75,293 |
| Enrolled Members (after deduplicating 40 raw duplicates) | 6,500 (8.63% enrollment rate) |
| Engaged Members (sessions or claims) | 6,388 (98.28% engagement rate) |
| Benefit Utilization Claims | 14,200 |
| Total Reimbursed Benefit Spend | $17,504,869.35 |
| Cost per Engaged Member | $2,740.27 |
| Automated `schema.yml` Data Quality Assertions | 22 / 22 Passed (100%) |

## Key Takeaways

- **Enterprise drives the bulk of benefit spend:** Enterprise employers (8 accounts, 47,293 eligible employees) represent $11,384,650.67 of reimbursed spend and the highest enrollment rate (8.78%) and cost per engaged member ($2,789.67), compared to Mid-Market ($2,668.82) and Growth ($2,572.63).
- **Fertility & IVF is the largest care pathway:** 2,724 enrolled members (2,681 engaged) and $7,545,051.19 in reimbursed spend ($2,814.27 per engaged member), followed by Pregnancy & Postpartum ($5,201,103.66) and Menopause & Midlife ($3,656,796.96).
- **Cohort utilization peaks in Month 1:** Across 2025 enrollment cohorts, active utilization peaks in Month 1 at 66.9% and tapers to 22.4% by Month 6 as members complete initial consults and care plans.
- **Data contracts enforced before reporting:** `stg_members.sql` catches and removes 40 intentional duplicate member records using `ROW_NUMBER()`, and `src/run_models.py` verifies all 22 `unique`, `not_null`, `accepted_values`, and foreign-key `relationships` checks from `models/schema.yml`.

## Visuals

![Cohort Utilization Retention](assets/cohort_utilization.png)

![Employer Tier Adoption](assets/employer_tier_adoption.png)

![Cost per Engaged Member](assets/cost_per_engaged_member.png)

![Data Quality Checks Summary](assets/dq_checks_summary.png)

## Warehouse DAG Layout

- `models/staging/` — `stg_employer_accounts.sql`, `stg_members.sql` (deduplicated), `stg_benefits_claims.sql`, `stg_sessions.sql`
- `models/intermediate/` — `int_member_utilization.sql`, `int_monthly_cohorts.sql`
- `models/marts/` — `dim_employers.sql`, `dim_members.sql`, `fct_benefit_utilization.sql`, `mart_executive_kpis.sql`
- `models/schema.yml` — Column-level contracts (`unique`, `not_null`, `accepted_values`, `relationships`) parsed and run by `src/run_models.py` -> `outputs/dq_report.json`
- `tests/test_warehouse.py` — 5 `pytest` checks validating schema contract pass rate, deduplication, zero orphan keys, and metric reconciliation across fact and mart layers.

## Run Locally

```bash
pip install -r requirements.txt
python src/run_models.py
pytest -v
```

## Skills Demonstrated

SQL (CTEs, Window Functions, Joins, Aggregations) · dbt-Style Modeling (`staging -> intermediate -> marts`) · Data Quality Contracts (`schema.yml`) · Cohort Analysis · DuckDB · Python · `pytest`
