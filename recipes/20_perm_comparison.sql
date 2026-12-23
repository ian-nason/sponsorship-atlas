-- sponsorship-atlas recipe 20: PERM wage comparison (separate from LCA; a
-- PERM application is a permanent labor certification, not an LCA and not a
-- person). Modern PERM disclosures (FY2025+) carry NO pw level and NO pw
-- determination date (verified source-true against the raw workbooks,
-- 2026-12-22), so every schedule link is a named scenario across all four
-- levels, with sensitivity to the adjacent wage year.

CREATE SCHEMA IF NOT EXISTS atlas;

CREATE OR REPLACE VIEW atlas.perm_filings AS
SELECT case_number, fiscal_year, case_status,
       received_date, decision_date,
       employer_name, employer_state,
       soc_code AS soc_code_raw,
       CASE WHEN regexp_matches(soc_code, '^\d{2}-\d{4}')
            THEN substr(soc_code, 1, 7) END AS soc7,
       job_title,
       wage_offer_from, wage_offer_to, wage_offer_unit_of_pay,
       pw_wage, pw_unit_of_pay, pw_level, pw_determination_date,
       worksite_city, worksite_county, worksite_state, worksite_postal_code,
       CASE WHEN received_date IS NULL THEN NULL
            WHEN month(received_date) >= 7
            THEN printf('%d-%02d', year(received_date), (year(received_date)+1) % 100)
            ELSE printf('%d-%02d', year(received_date)-1, year(received_date) % 100)
       END AS wage_year_asof
FROM dol.perm;

-- Scenario link: when pw_level / pw_determination_date are absent (all of
-- FY2025-26), the schedule is shown as the full level ladder for the as-of
-- wage year AND the adjacent one (sensitivity), statuses as in recipe 10.
CREATE OR REPLACE VIEW atlas.perm_schedule_scenarios AS
WITH f AS (
  SELECT p.*,
         upper(trim(regexp_replace(coalesce(p.worksite_county, ''),
               ' (COUNTY|PARISH|BOROUGH|CENSUS AREA|MUNICIPIO|MUNICIPALITY|CITY AND BOROUGH|CITY)$',
               ''))) AS county_norm
  FROM atlas.perm_filings p
), r AS (
  SELECT f.*, c.resolved_areas, c.area_if_unique
  FROM f
  LEFT JOIN atlas.county_area_resolution c
    ON c.wage_year = f.wage_year_asof
   AND c.state_ab = f.worksite_state
   AND c.county_norm = f.county_norm AND f.county_norm != ''
)
SELECT r.*, sw.wage_year AS scenario_wage_year,
       CASE WHEN sw.wage_year = r.wage_year_asof
            THEN 'asof received_date' ELSE 'adjacent wage year (sensitivity)' END AS scenario,
       sw.geo_lvl, sw.label AS schedule_label,
       sw.level1, sw.level2, sw.level3, sw.level4,
       CASE
         WHEN r.received_date IS NULL OR r.soc7 IS NULL
           OR r.county_norm = '' OR r.worksite_state IS NULL THEN 'unavailable'
         WHEN r.resolved_areas IS NULL THEN 'unavailable'
         WHEN r.resolved_areas > 1 THEN 'ambiguous'
         WHEN sw.area IS NULL THEN 'unavailable'
         WHEN r.pw_level IS NULL THEN 'inferred_benchmark'
         ELSE 'inferred_benchmark'
       END AS comparison_status,
       CASE
         WHEN r.received_date IS NULL THEN 'missing received_date'
         WHEN r.soc7 IS NULL THEN 'SOC missing/malformed'
         WHEN r.county_norm = '' OR r.worksite_state IS NULL THEN 'worksite county/state missing'
         WHEN r.resolved_areas IS NULL THEN 'county not in vintage geography'
         WHEN r.resolved_areas > 1 THEN 'county maps to multiple wage areas'
         WHEN sw.area IS NULL THEN 'no schedule row for area x SOC in scenario wage year'
         WHEN r.pw_level IS NULL
           THEN 'source carries no pw level (FY2025+ form): full level ladder scenario'
         ELSE 'level present: leveled benchmark'
       END AS comparison_reason
FROM r
LEFT JOIN oflc.schedule_wages sw
  ON sw.schedule_family = 'ALC'
 AND sw.area = r.area_if_unique
 AND sw.soc_code = r.soc7
 AND r.resolved_areas = 1
 AND sw.wage_year IN (r.wage_year_asof,
       printf('%d-%02d', CAST(substr(r.wage_year_asof,1,4) AS INT) - 1,
              CAST(substr(r.wage_year_asof,1,4) AS INT) % 100));
