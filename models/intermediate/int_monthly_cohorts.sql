-- Intermediate: Monthly enrollment cohorts and active retention by month offset
CREATE OR REPLACE TABLE int_monthly_cohorts AS
WITH member_activity AS (
    SELECT DISTINCT member_id, service_month AS activity_month FROM stg_benefits_claims
    UNION
    SELECT DISTINCT member_id, session_month AS activity_month FROM stg_sessions
),
cohort_sizes AS (
    SELECT cohort_month, COUNT(*) AS cohort_members
    FROM stg_members
    GROUP BY cohort_month
),
joined AS (
    SELECT
        m.cohort_month,
        DATE_DIFF('month', m.cohort_month, a.activity_month) AS months_since_enroll,
        COUNT(DISTINCT a.member_id) AS active_members
    FROM stg_members m
    JOIN member_activity a ON m.member_id = a.member_id
    WHERE a.activity_month >= m.cohort_month
      AND DATE_DIFF('month', m.cohort_month, a.activity_month) BETWEEN 0 AND 11
    GROUP BY 1, 2
)
SELECT
    STRFTIME(j.cohort_month, '%Y-%m') AS cohort_month,
    j.months_since_enroll,
    cs.cohort_members,
    j.active_members,
    ROUND(100.0 * j.active_members / NULLIF(cs.cohort_members, 0), 2) AS retention_pct
FROM joined j
JOIN cohort_sizes cs ON j.cohort_month = cs.cohort_month
ORDER BY 1, 2;
