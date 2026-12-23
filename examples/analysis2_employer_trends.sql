-- Analysis 2: employer sponsorship trends, filing year and decision year
-- kept strictly separate. Counts are FILINGS (an LCA/PERM application is not
-- a person, petition or hire). Fiscal_year is the DISCLOSURE-FILE year, which
-- is a release label — trends below use the filings' own dates.

-- 2a. LCA H-1B filings by filing year (received_date) vs decision year
SELECT year(received_date) AS filing_year,
       year(decision_date) AS decision_year,
       count(*) AS lca_filings
FROM dol.lca WHERE visa_class = 'H-1B'
  AND received_date IS NOT NULL
GROUP BY 1, 2
HAVING filing_year >= 2021
ORDER BY filing_year, decision_year;

-- 2b. top employers by H-1B LCA filings in filing-year 2025, with their
--     certified share over the SAME filings (decision whenever it came)
SELECT upper(trim(employer_name)) AS employer_name_norm,
       count(*) AS filings_2025,
       count(*) FILTER (case_status ILIKE 'Certified%') AS certified,
       round(count(*) FILTER (case_status ILIKE 'Certified%') * 100.0 / count(*), 1)
         AS certified_pct_of_these_filings
FROM dol.lca
WHERE visa_class = 'H-1B' AND year(received_date) = 2025
GROUP BY 1 ORDER BY filings_2025 DESC LIMIT 15;

-- 2c. PERM: filing-to-decision lag structure (why the two years differ)
SELECT year(received_date) AS filing_year,
       count(*) AS applications,
       count(*) FILTER (year(decision_date) = year(received_date)) AS decided_same_year,
       count(*) FILTER (year(decision_date) > year(received_date)) AS decided_later,
       count(*) FILTER (decision_date IS NULL) AS no_decision_date
FROM dol.perm
WHERE received_date IS NOT NULL AND year(received_date) BETWEEN 2020 AND 2026
GROUP BY 1 ORDER BY 1;
