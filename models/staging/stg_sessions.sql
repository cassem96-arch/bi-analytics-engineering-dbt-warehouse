-- Staging: Care navigation & platform engagement sessions
CREATE OR REPLACE VIEW stg_sessions AS
SELECT
    CAST(session_id AS INTEGER) AS session_id,
    CAST(member_id AS INTEGER) AS member_id,
    CAST(session_date AS DATE) AS session_date,
    DATE_TRUNC('month', CAST(session_date AS DATE)) AS session_month,
    TRIM(channel) AS channel,
    CAST(duration_minutes AS INTEGER) AS duration_minutes,
    CAST(completed_care_plan AS INTEGER) AS completed_care_plan
FROM read_csv_auto('data/raw_sessions.csv', HEADER=TRUE)
WHERE session_id IS NOT NULL;
