-- Mart Summary: Executive BI KPI rollup by employer tier and overall
CREATE OR REPLACE TABLE mart_executive_kpis AS
SELECT
    employer_tier,
    COUNT(*) AS employer_count,
    SUM(eligible_employees) AS eligible_employees,
    SUM(enrolled_members) AS enrolled_members,
    SUM(engaged_members) AS engaged_members,
    ROUND(100.0 * SUM(enrolled_members) / NULLIF(SUM(eligible_employees), 0), 2) AS enrollment_rate_pct,
    ROUND(100.0 * SUM(engaged_members) / NULLIF(SUM(enrolled_members), 0), 2) AS engagement_rate_pct,
    ROUND(SUM(total_reimbursed), 2) AS total_reimbursed,
    ROUND(SUM(total_reimbursed) / NULLIF(SUM(engaged_members), 0), 2) AS cost_per_engaged_member
FROM dim_employers
GROUP BY employer_tier
ORDER BY total_reimbursed DESC;
