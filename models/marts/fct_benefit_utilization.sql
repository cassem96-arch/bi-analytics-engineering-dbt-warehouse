-- Mart Fact: Claim-level benefit utilization joined to employer tier and member pathway
CREATE OR REPLACE TABLE fct_benefit_utilization AS
SELECT
    c.claim_id,
    c.member_id,
    c.employer_id,
    e.employer_tier,
    m.care_pathway,
    c.service_date,
    STRFTIME(c.service_month, '%Y-%m') AS service_month,
    c.service_category,
    c.claim_status,
    c.claim_amount,
    c.reimbursed_amount
FROM stg_benefits_claims c
JOIN stg_members m ON c.member_id = m.member_id
JOIN stg_employer_accounts e ON c.employer_id = e.employer_id;
