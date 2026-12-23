-- sponsorship-atlas recipe 10: filing-level wage comparison (LCA H-1B)
-- Requires: ATTACH of `dol` (Nason/dol-visas-database, pinned) and
--           `oflc` (Nason/oflc-wages-database, pinned) — see recipes/00_attach.sql.
--
-- Grain discipline:
--   * one row per FILING (LCA application row in the disclosure file);
--     positions are NEVER multiplied across worksites. The disclosure carries
--     the PRIMARY worksite only; filings with total_worksite_locations > 1
--     are labeled multi_site_unresolved and get status 'ambiguous'.
--   * an LCA is an application, not a person, petition, or hire.
--   * H-1B only here; H-1B1 Chile/Singapore and E-3 are separate recipes
--     (same shape, different visa_class filter) — never pooled.
--
-- Status vocabulary (every comparison link carries one + a reason):
--   exact              schedule row identified by the filing's own OES year
--                      (NOT POSSIBLE against the current published dol-visas
--                      revision: pw_oes_year is NULL for FY2020+ due to a
--                      loader defect fixed upstream on 2026-12-22, rebuild
--                      pending; statuses stay 'inferred_benchmark' until then)
--   inferred_benchmark schedule wage modeled under the named scenario
--                      "wage year in effect on received_date" (July 1-June 30
--                      boundary), worksite county resolved to exactly one
--                      wage area, level taken from the filing
--   alternative_source the filing's stated PW came from a survey/CBA/other
--                      source; the OES schedule value is still shown but is
--                      NOT the filing's claimed source
--   ambiguous          county resolves to >1 wage area in the vintage (town-
--                      split states), or the filing is multi-site unresolved
--   unavailable        missing worksite/SOC/date/level or out-of-scope date;
--                      the reason names the missing piece
--
-- NEVER done here (binding): picking the level nearest the wage; inferring
-- calendar coverage from an FY label; applying EDC educational rates by
-- employer-name guess (family is a parameter, default ALC); presenting a gap
-- as a legal finding. Unit conversion appears only as the clearly labeled
-- fte2080 scenario columns.

CREATE SCHEMA IF NOT EXISTS atlas;

-- 1) filing/worksite grain --------------------------------------------------
CREATE OR REPLACE VIEW atlas.lca_filings AS
SELECT case_number, fiscal_year, visa_class, case_status,
       received_date, decision_date, begin_date, end_date,
       employer_name, employer_state,
       soc_code AS soc_code_raw,
       CASE WHEN regexp_matches(soc_code, '^\d{2}-\d{4}')
            THEN substr(soc_code, 1, 7) END AS soc7,
       job_title, full_time_position,
       wage_rate_of_pay_from, wage_rate_of_pay_to, wage_unit_of_pay,
       prevailing_wage, pw_unit_of_pay, pw_wage_level,
       pw_wage_source, pw_other_source, pw_survey_name,
       worksite_city, worksite_county, worksite_state, worksite_postal_code,
       total_worker_positions, total_worksite_locations,
       coalesce(total_worksite_locations, 1) > 1 AS multi_site_unresolved,
       -- as-of scenario: wage year in effect on received_date (July 1 roll)
       CASE WHEN received_date IS NULL THEN NULL
            WHEN month(received_date) >= 7
            THEN printf('%d-%02d', year(received_date), (year(received_date)+1) % 100)
            ELSE printf('%d-%02d', year(received_date)-1, year(received_date) % 100)
       END AS wage_year_asof
FROM dol.lca
WHERE visa_class = 'H-1B';

-- 2) county -> wage-area resolution within a vintage ------------------------
-- Geography lists one row per constituent county/town. New England states are
-- town-split: one county can sit in several wage areas; such matches stay and
-- are counted, with resolved_areas > 1 => 'ambiguous'. Nothing is dropped.
CREATE OR REPLACE VIEW atlas.county_area_resolution AS
SELECT wage_year, state_ab,
       upper(trim(regexp_replace(county_town_name,
             ' (County|Parish|Borough|Census Area|Municipio|Municipality|City and Borough|city|City)$',
             ''))) AS county_norm,
       count(DISTINCT area) AS resolved_areas,
       min(area) AS area_if_unique
FROM oflc.geography
GROUP BY 1, 2, 3;

-- 3) schedule lookup at the comparison grain --------------------------------
CREATE OR REPLACE VIEW atlas.schedule_by_area AS
SELECT wage_year, schedule_family, area, soc_code, geo_lvl,
       level1, level2, level3, level4, average, label
FROM oflc.schedule_wages;

-- 4) the comparison links ---------------------------------------------------
-- Parameterized by schedule family: default ALC (all industries). EDC is only
-- for ACWIA institutions and is NEVER chosen by employer-name guessing.
CREATE OR REPLACE VIEW atlas.lca_wage_comparison AS
WITH f AS (
  SELECT f.*,
         upper(trim(regexp_replace(coalesce(f.worksite_county, ''),
               ' (COUNTY|PARISH|BOROUGH|CENSUS AREA|MUNICIPIO|MUNICIPALITY|CITY AND BOROUGH|CITY)$',
               ''))) AS county_norm
  FROM atlas.lca_filings f
), r AS (
  SELECT f.*, c.resolved_areas, c.area_if_unique
  FROM f
  LEFT JOIN atlas.county_area_resolution c
    ON c.wage_year = f.wage_year_asof
   AND c.state_ab = f.worksite_state
   AND c.county_norm = f.county_norm AND f.county_norm != ''
), s AS (
  SELECT r.*,
         sw.geo_lvl, sw.label AS schedule_label,
         sw.level1, sw.level2, sw.level3, sw.level4,
         CASE r.pw_wage_level WHEN 'I' THEN sw.level1 WHEN 'II' THEN sw.level2
                              WHEN 'III' THEN sw.level3 WHEN 'IV' THEN sw.level4 END
           AS schedule_wage_at_level
  FROM r
  LEFT JOIN atlas.schedule_by_area sw
    ON sw.wage_year = r.wage_year_asof
   AND sw.schedule_family = 'ALC'
   AND sw.area = r.area_if_unique
   AND sw.soc_code = r.soc7
   AND r.resolved_areas = 1
)
SELECT *,
  -- labeled full-time scenario ONLY (2,080 h/yr); never a silent conversion
  CASE WHEN wage_unit_of_pay = 'Hour'
       THEN wage_rate_of_pay_from * 2080 END AS offer_from_fte2080_annual_scenario,
  CASE WHEN schedule_label IS DISTINCT FROM 'Annual Wage'
       THEN schedule_wage_at_level * 2080 END AS schedule_fte2080_annual_scenario,
  CASE
    WHEN received_date IS NULL
      THEN 'unavailable'
    WHEN wage_year_asof < '2021-22' OR wage_year_asof > '2026-27'
      THEN 'unavailable'
    WHEN soc7 IS NULL
      THEN 'unavailable'
    WHEN county_norm = '' OR worksite_state IS NULL
      THEN 'unavailable'
    WHEN resolved_areas IS NULL
      THEN 'unavailable'
    WHEN multi_site_unresolved OR resolved_areas > 1
      THEN 'ambiguous'
    WHEN geo_lvl IS NULL
      THEN 'unavailable'
    WHEN pw_wage_level IS NULL AND schedule_wage_at_level IS NULL
      THEN 'unavailable'
    WHEN pw_other_source IS NOT NULL OR pw_survey_name IS NOT NULL
      THEN 'alternative_source'
    WHEN schedule_wage_at_level IS NOT NULL OR level1 IS NOT NULL
      THEN 'inferred_benchmark'
    ELSE 'unavailable'
  END AS comparison_status,
  CASE
    WHEN received_date IS NULL THEN 'missing received_date (no as-of)'
    WHEN wage_year_asof < '2021-22' OR wage_year_asof > '2026-27'
      THEN 'received_date outside covered wage years 2021-07-01..2027-06-30'
    WHEN soc7 IS NULL THEN 'SOC code missing or malformed'
    WHEN county_norm = '' OR worksite_state IS NULL THEN 'worksite county/state missing'
    WHEN resolved_areas IS NULL THEN 'worksite county not found in vintage geography'
    WHEN multi_site_unresolved THEN 'filing reports >1 worksite; disclosure carries only the primary'
    WHEN resolved_areas > 1 THEN 'county maps to multiple wage areas (town-split geography)'
    WHEN geo_lvl IS NULL THEN 'no ALC schedule row for area x SOC in the as-of wage year'
    WHEN pw_wage_level IS NULL AND schedule_wage_at_level IS NULL
      THEN 'no wage level on filing: levels I-IV shown as unlabeled-level scenario'
    WHEN pw_other_source IS NOT NULL OR pw_survey_name IS NOT NULL
      THEN 'filing states a non-OES prevailing-wage source (survey/CBA/other)'
    WHEN schedule_wage_at_level IS NULL AND schedule_label IS NOT NULL
      THEN 'schedule row has no leveled wage (label: ' || schedule_label ||
           '); average is H-2 only and is not substituted'
    ELSE 'schedule wage modeled: wage year in effect on received_date, ALC family, primary worksite county'
  END AS comparison_reason
FROM s;

-- 5) the first useful result -----------------------------------------------
-- For a selected worksite / occupation / period / level: the filing's offer
-- range (a), its stated PW (b), the modeled OFLC schedule wage (c), the OEWS
-- market wage (d — BLOCKED: BLS returned HTTP 403 to plain clients on all
-- four official endpoints on 2026-12-22; shown as a labeled unavailable
-- column, never silently substituted), plus how many filings are comparable
-- and why the others are not.
CREATE OR REPLACE VIEW atlas.comparable_filing_counts AS
SELECT wage_year_asof, worksite_state, county_norm, soc7, pw_wage_level,
       comparison_status, comparison_reason, count(*) AS filings
FROM atlas.lca_wage_comparison
GROUP BY 1, 2, 3, 4, 5, 6, 7;
