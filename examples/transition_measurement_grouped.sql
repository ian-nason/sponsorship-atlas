-- sponsorship-atlas: v0.1.0 -> v0.2.0 status transition measurement,
-- grouped-with-multiplicity form (audit-verified, 2026-12-23 independent audit
-- section 5; replayed identically on pins c2c05813 and 5b96f242 on 2026-12-26).
--
-- Method (binding): BOTH status rules are computed on the SAME input rows.
-- Identical rule inputs are first collapsed with count(*) multiplicities
-- (7,413,154 H-1B release rows -> 1,362,230 groups), then both CASE rules are
-- evaluated once per group and re-expanded by the carried n_rows. NEVER pair
-- the two rules via LCA case numbers (not unique across fiscal years) or
-- physical row position.
--
-- Expects `dol` (dol-visas) and `oflc` (oflc-wages) already attached
-- (see recipes/00_attach.sql / manifest.json pins). Produces temp table
-- `shifts`; read it with, for example:
--   SELECT old_status, new_status, sum(n) AS release_rows,
--          sum(n) FILTER (WHERE is_latest) AS latest_rows
--   FROM shifts GROUP BY 1,2 ORDER BY 1,2;
-- Report release rows (7,413,154) and latest records (6,809,483) TOGETHER.

CREATE SCHEMA IF NOT EXISTS atlas;

-- 1) filing/worksite grain --------------------------------------------------
CREATE OR REPLACE VIEW atlas.lca_filings AS
SELECT case_number, fiscal_year, is_latest, visa_class, case_status,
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
       -- v0.2.0: the filing's own stated OES wage year (employer-determined
       -- OES wage, ETA-9035 item 13b). Usable only when it is a clean
       -- July 1 - June 30 pair; bare years ('2018') and odd windows
       -- ('10/08/2020 - 6/30/2021', the vacated IFR window) stay NULL here
       -- and are reported, never guessed.
       pw_oes_year,
       CASE WHEN TRY_CAST(regexp_extract(pw_oes_year,
                 '^0?7/0?1/(\d{4})\s*-\s*0?6/30/(\d{4})$', 1) AS INT) + 1
                 = TRY_CAST(regexp_extract(pw_oes_year,
                 '^0?7/0?1/(\d{4})\s*-\s*0?6/30/(\d{4})$', 2) AS INT)
            THEN printf('%d-%02d',
                 TRY_CAST(regexp_extract(pw_oes_year,
                     '^0?7/0?1/(\d{4})\s*-\s*0?6/30/(\d{4})$', 1) AS INT),
                 TRY_CAST(regexp_extract(pw_oes_year,
                     '^0?7/0?1/(\d{4})\s*-\s*0?6/30/(\d{4})$', 2) AS INT) % 100)
       END AS wage_year_stated,
       -- as-of scenario: wage year in effect on received_date (July 1 roll)
       CASE WHEN received_date IS NULL THEN NULL
            WHEN month(received_date) >= 7
            THEN printf('%d-%02d', year(received_date), (year(received_date)+1) % 100)
            ELSE printf('%d-%02d', year(received_date)-1, year(received_date) % 100)
       END AS wage_year_asof
FROM dol.lca
WHERE visa_class = 'H-1B';


CREATE TEMP TABLE county_area_resolution AS
SELECT wage_year, state_ab,
       upper(trim(regexp_replace(county_town_name,
             ' (County|Parish|Borough|Census Area|Municipio|Municipality|City and Borough|city|City)$',
             ''))) AS county_norm,
       count(DISTINCT area) AS resolved_areas,
       min(area) AS area_if_unique
FROM oflc.geography
GROUP BY 1, 2, 3;


CREATE TEMP TABLE schedule_by_area AS SELECT wage_year,area,soc_code,geo_lvl,level1,level2,level3,level4 FROM oflc.schedule_wages WHERE schedule_family='ALC';
CREATE TEMP TABLE grouped AS
select fiscal_year, is_latest, worksite_state, worksite_county, soc7, wage_year_asof,wage_year_stated, multi_site_unresolved, pw_wage_level, 
case when received_date is not null then 1 end as received_date, 
case when pw_other_source is not null then 1 end as pw_other_source,
case when pw_survey_name is not null then 1 end as pw_survey_name,count(*) n_rows
from atlas.lca_filings group by all;
create temp table shifts as select fiscal_year,is_latest,old_status,new_status,sum(n_rows) n, sum(if(wage_year_asof is distinct from wage_year_used,n_rows,0)) switched_vintage, sum(if(schedule_wage_at_level is distinct from schedule_wage_at_level_stated and new_status='exact',n_rows,0)) price_changed from (WITH f AS (
  SELECT f.*,
         upper(trim(regexp_replace(coalesce(f.worksite_county, ''),
               ' (COUNTY|PARISH|BOROUGH|CENSUS AREA|MUNICIPIO|MUNICIPALITY|CITY AND BOROUGH|CITY)$',
               ''))) AS county_norm
  FROM grouped f
), r AS (
  SELECT f.*, c.resolved_areas, c.area_if_unique,
         c2.resolved_areas AS resolved_areas_stated,
         c2.area_if_unique AS area_if_unique_stated
  FROM f
  LEFT JOIN county_area_resolution c
    ON c.wage_year = f.wage_year_asof
   AND c.state_ab = f.worksite_state
   AND c.county_norm = nullif(f.county_norm,'')
  LEFT JOIN county_area_resolution c2
    ON c2.wage_year = f.wage_year_stated
   AND c2.state_ab = f.worksite_state
   AND c2.county_norm = nullif(f.county_norm,'')
), s AS (
  SELECT r.*,
         sw.geo_lvl, 
         sw.level1, sw.level2, sw.level3, sw.level4,
         CASE r.pw_wage_level WHEN 'I' THEN sw.level1 WHEN 'II' THEN sw.level2
                              WHEN 'III' THEN sw.level3 WHEN 'IV' THEN sw.level4 END
           AS schedule_wage_at_level,
         sw2.geo_lvl AS geo_lvl_stated, 
         CASE r.pw_wage_level WHEN 'I' THEN sw2.level1 WHEN 'II' THEN sw2.level2
                              WHEN 'III' THEN sw2.level3 WHEN 'IV' THEN sw2.level4 END
           AS schedule_wage_at_level_stated
  FROM r
  LEFT JOIN schedule_by_area sw
    ON sw.wage_year = r.wage_year_asof
   
   AND sw.area = case when r.resolved_areas=1 then r.area_if_unique end
   AND sw.soc_code = r.soc7
   
  LEFT JOIN schedule_by_area sw2
    ON sw2.wage_year = r.wage_year_stated
   
   AND sw2.area = case when r.resolved_areas_stated=1 then r.area_if_unique_stated end
   AND sw2.soc_code = r.soc7
   
)
SELECT fiscal_year,is_latest,n_rows,wage_year_asof,schedule_wage_at_level,schedule_wage_at_level_stated,
CASE WHEN wage_year_stated BETWEEN '2021-22' AND '2026-27'
            AND resolved_areas_stated = 1 AND geo_lvl_stated IS NOT NULL
            AND pw_wage_level IS NOT NULL AND schedule_wage_at_level_stated IS NOT NULL
            AND pw_other_source IS NULL AND pw_survey_name IS NULL
            AND NOT multi_site_unresolved
       THEN wage_year_stated ELSE wage_year_asof END AS wage_year_used,
  CASE
    -- structural blocks first: no schedule link of any kind without these
    WHEN soc7 IS NULL
      THEN 'unavailable'
    WHEN county_norm = '' OR worksite_state IS NULL
      THEN 'unavailable'
    WHEN multi_site_unresolved
      THEN 'ambiguous'
    -- the filing's CLAIMED source wins over any OES lookup
    WHEN pw_other_source IS NOT NULL OR pw_survey_name IS NOT NULL
      THEN 'alternative_source'
    -- v0.2.0: exact = the filing's own stated OES wage year identifies the
    -- schedule row (year only; family/worksite/SOC/level applicability still
    -- assumed — audit caution, binding)
    WHEN wage_year_stated BETWEEN '2021-22' AND '2026-27'
         AND resolved_areas_stated = 1 AND geo_lvl_stated IS NOT NULL
         AND pw_wage_level IS NOT NULL AND schedule_wage_at_level_stated IS NOT NULL
      THEN 'exact'
    -- modeled as-of path, unchanged from v0.1.0
    WHEN received_date IS NULL
      THEN 'unavailable'
    WHEN wage_year_asof < '2021-22' OR wage_year_asof > '2026-27'
      THEN 'unavailable'
    WHEN resolved_areas IS NULL
      THEN 'unavailable'
    WHEN resolved_areas > 1
      THEN 'ambiguous'
    WHEN geo_lvl IS NULL
      THEN 'unavailable'
    WHEN pw_wage_level IS NULL AND schedule_wage_at_level IS NULL
      THEN 'unavailable'
    WHEN schedule_wage_at_level IS NOT NULL OR level1 IS NOT NULL
      THEN 'inferred_benchmark'
    ELSE 'unavailable'
  END AS new_status, CASE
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
  END AS old_status FROM s) group by 1,2,3,4;
