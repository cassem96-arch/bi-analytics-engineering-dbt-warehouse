-- Staging: Employer accounts standardized and typed
CREATE OR REPLACE VIEW stg_employer_accounts AS
SELECT
    CAST(employer_id AS INTEGER) AS employer_id,
    TRIM(employer_name) AS employer_name,
    TRIM(employer_tier) AS employer_tier,
    TRIM(industry) AS industry,
    CAST(eligible_employees AS INTEGER) AS eligible_employees,
    CAST(annual_benefit_cap AS DOUBLE) AS annual_benefit_cap,
    CAST(launch_date AS DATE) AS launch_date
FROM read_csv_auto('data/raw_employers.csv', HEADER=TRUE)
WHERE employer_id IS NOT NULL;
