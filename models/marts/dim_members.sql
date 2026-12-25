-- Mart Dimension: Member profile enriched with employer tier and engagement status
CREATE OR REPLACE TABLE dim_members AS
SELECT
    u.member_id,
    u.employer_id,
    e.employer_tier,
    u.enrolled_date,
    STRFTIME(u.cohort_month, '%Y-%m') AS cohort_month,
    u.care_pathway,
    u.region,
    u.is_engaged,
    u.has_care_plan,
    u.total_claims,
    u.total_sessions,
    u.total_reimbursed_amount
FROM int_member_utilization u
JOIN stg_employer_accounts e ON u.employer_id = e.employer_id;
