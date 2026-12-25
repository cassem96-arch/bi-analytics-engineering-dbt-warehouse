-- Mart Dimension: Employer accounts with adoption and spend metrics
CREATE OR REPLACE TABLE dim_employers AS
WITH mem AS (
    SELECT
        employer_id,
        COUNT(*) AS enrolled_members,
        SUM(is_engaged) AS engaged_members,
        ROUND(SUM(total_reimbursed_amount), 2) AS total_reimbursed
    FROM int_member_utilization
    GROUP BY employer_id
)
SELECT
    e.employer_id,
    e.employer_name,
    e.employer_tier,
    e.industry,
    e.eligible_employees,
    e.annual_benefit_cap,
    e.launch_date,
    COALESCE(m.enrolled_members, 0) AS enrolled_members,
    COALESCE(m.engaged_members, 0) AS engaged_members,
    ROUND(100.0 * COALESCE(m.enrolled_members, 0) / NULLIF(e.eligible_employees, 0), 2) AS enrollment_rate_pct,
    ROUND(100.0 * COALESCE(m.engaged_members, 0) / NULLIF(m.enrolled_members, 0), 2) AS engagement_rate_pct,
    COALESCE(m.total_reimbursed, 0.0) AS total_reimbursed,
    ROUND(COALESCE(m.total_reimbursed, 0.0) / NULLIF(m.engaged_members, 0), 2) AS cost_per_engaged_member
FROM stg_employer_accounts e
LEFT JOIN mem m ON e.employer_id = m.employer_id;
