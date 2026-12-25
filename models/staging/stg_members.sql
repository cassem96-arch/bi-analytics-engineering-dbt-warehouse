-- Staging: Enrolled benefit members deduplicated by member_id
CREATE OR REPLACE VIEW stg_members AS
WITH ranked AS (
    SELECT
        CAST(member_id AS INTEGER) AS member_id,
        CAST(employer_id AS INTEGER) AS employer_id,
        CAST(enrolled_date AS DATE) AS enrolled_date,
        DATE_TRUNC('month', CAST(enrolled_date AS DATE)) AS cohort_month,
        TRIM(care_pathway) AS care_pathway,
        TRIM(region) AS region,
        ROW_NUMBER() OVER (PARTITION BY member_id ORDER BY enrolled_date ASC) AS rn
    FROM read_csv_auto('data/raw_members.csv', HEADER=TRUE)
    WHERE member_id IS NOT NULL
)
SELECT member_id, employer_id, enrolled_date, cohort_month, care_pathway, region
FROM ranked
WHERE rn = 1;
