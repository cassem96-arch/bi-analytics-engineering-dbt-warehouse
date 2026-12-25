-- Intermediate: Member-level lifetime utilization and engagement rollup
CREATE OR REPLACE TABLE int_member_utilization AS
WITH claim_agg AS (
    SELECT
        member_id,
        COUNT(*) AS total_claims,
        COUNT(*) FILTER (WHERE claim_status = 'Approved') AS approved_claims,
        ROUND(SUM(claim_amount), 2) AS total_billed_amount,
        ROUND(SUM(reimbursed_amount), 2) AS total_reimbursed_amount,
        MIN(service_date) AS first_claim_date,
        MAX(service_date) AS last_claim_date
    FROM stg_benefits_claims
    GROUP BY member_id
),
session_agg AS (
    SELECT
        member_id,
        COUNT(*) AS total_sessions,
        SUM(duration_minutes) AS total_session_minutes,
        MAX(completed_care_plan) AS has_care_plan
    FROM stg_sessions
    GROUP BY member_id
)
SELECT
    m.member_id,
    m.employer_id,
    m.enrolled_date,
    m.cohort_month,
    m.care_pathway,
    m.region,
    COALESCE(c.total_claims, 0) AS total_claims,
    COALESCE(c.approved_claims, 0) AS approved_claims,
    COALESCE(c.total_billed_amount, 0.0) AS total_billed_amount,
    COALESCE(c.total_reimbursed_amount, 0.0) AS total_reimbursed_amount,
    COALESCE(s.total_sessions, 0) AS total_sessions,
    COALESCE(s.total_session_minutes, 0) AS total_session_minutes,
    COALESCE(s.has_care_plan, 0) AS has_care_plan,
    CASE WHEN COALESCE(s.total_sessions, 0) > 0 OR COALESCE(c.total_claims, 0) > 0 THEN 1 ELSE 0 END AS is_engaged,
    c.first_claim_date,
    c.last_claim_date
FROM stg_members m
LEFT JOIN claim_agg c ON m.member_id = c.member_id
LEFT JOIN session_agg s ON m.member_id = s.member_id;
