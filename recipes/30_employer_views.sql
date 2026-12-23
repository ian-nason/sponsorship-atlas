-- sponsorship-atlas recipe 30: INDEPENDENT employer-year views (no join).
--
-- Linkage decision (2026-12-22, documented in the atlas README): the
-- cross-catalog employer join is WITHHELD in this release.
--   * The USCIS H-1B Employer Data Hub — the third leg and the only
--     decision-side source — is hard-blocked for plain HTTP clients
--     (Akamai 403 on the hub page, the archive file list, and direct data
--     file URLs, 2026-12-22T23:36Z), so an audited alias bridge cannot be
--     tested against petition-side employer spellings at all.
--   * Within-DOL linkage (LCA<->PERM) would rest on the FEIN, which must not
--     be exposed or made reversible in any published artifact; a salted
--     opaque key is only meaningful once there is a cross-source bridge
--     worth auditing.
-- What ships instead: per-source employer-year statistics at each source's
-- own grain. employer_key below is an OPAQUE within-session key (dense rank
-- over normalized name), NOT stable across releases and NOT a company id;
-- raw employer names stay available because they are already public in the
-- source disclosures.
--
-- An LCA is an application, not a petition or a hire; counts here are filing
-- counts. No petition-to-LCA conversion rate exists in this catalog.

CREATE SCHEMA IF NOT EXISTS atlas;

CREATE OR REPLACE VIEW atlas.lca_employer_year AS
SELECT fiscal_year,
       upper(trim(employer_name)) AS employer_name_norm,
       count(*) AS filings,
       count(*) FILTER (case_status ILIKE 'Certified%') AS certified_filings,
       count(DISTINCT worksite_state) AS worksite_states,
       sum(total_worker_positions) AS positions_requested_sum_not_people
FROM dol.lca
WHERE visa_class = 'H-1B'
GROUP BY 1, 2;

CREATE OR REPLACE VIEW atlas.perm_employer_year AS
SELECT fiscal_year,
       upper(trim(employer_name)) AS employer_name_norm,
       count(*) AS filings,
       count(*) FILTER (case_status ILIKE 'Certified%') AS certified_filings,
       count(DISTINCT worksite_state) AS worksite_states
FROM dol.perm
GROUP BY 1, 2;

-- filing year vs decision year, kept apart (analysis 2 input)
CREATE OR REPLACE VIEW atlas.perm_filing_vs_decision_year AS
SELECT year(received_date) AS filing_year,
       year(decision_date) AS decision_year,
       count(*) AS applications
FROM dol.perm
GROUP BY 1, 2;
