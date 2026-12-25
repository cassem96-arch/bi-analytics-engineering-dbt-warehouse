-- Staging: Benefit utilization claims cleaned and standardized
CREATE OR REPLACE VIEW stg_benefits_claims AS
SELECT
    CAST(claim_id AS INTEGER) AS claim_id,
    CAST(member_id AS INTEGER) AS member_id,
    CAST(employer_id AS INTEGER) AS employer_id,
    CAST(service_date AS DATE) AS service_date,
    DATE_TRUNC('month', CAST(service_date AS DATE)) AS service_month,
    TRIM(service_category) AS service_category,
    TRIM(claim_status) AS claim_status,
    ROUND(CAST(claim_amount AS DOUBLE), 2) AS claim_amount,
    ROUND(CAST(reimbursed_amount AS DOUBLE), 2) AS reimbursed_amount
FROM read_csv_auto('data/raw_benefits_claims.csv', HEADER=TRUE)
WHERE claim_id IS NOT NULL
  AND claim_amount >= 0;
