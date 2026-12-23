-- Analysis 1: wage offers vs stated prevailing wage vs modeled schedule wage
-- by SOC x worksite. Example slice: software developers (15-1252), Santa
-- Clara County CA, wage year 2025-26, hourly-unit filings (no conversion).
-- Comparability is explicit: counts per status first, then the comparable rows.

-- 1a. the denominator: every filing in the slice, by status and reason
SELECT comparison_status, comparison_reason, count(*) AS filings
FROM atlas.lca_wage_comparison
WHERE soc7 = '15-1252' AND worksite_state = 'CA'
  AND county_norm = 'SANTA CLARA' AND wage_year_asof = '2025-26'
GROUP BY 1, 2 ORDER BY filings DESC;

-- 1b. comparable filings: offer vs stated PW vs modeled schedule, like units only
SELECT case_number, pw_wage_level,
       wage_rate_of_pay_from, wage_rate_of_pay_to, wage_unit_of_pay,
       prevailing_wage, pw_unit_of_pay,
       schedule_wage_at_level,
       round(prevailing_wage - schedule_fte2080_annual_scenario, 2)
         AS stated_minus_schedule_fte2080_annual_scenario,
       comparison_status
FROM atlas.lca_wage_comparison
WHERE soc7 = '15-1252' AND worksite_state = 'CA'
  AND county_norm = 'SANTA CLARA' AND wage_year_asof = '2025-26'
  AND comparison_status = 'inferred_benchmark'
  AND wage_unit_of_pay = 'Year' AND pw_unit_of_pay = 'Year'
ORDER BY case_number LIMIT 20;

-- 1c. distribution summary for the slice (annual-unit filings)
SELECT pw_wage_level, count(*) AS filings,
       median(wage_rate_of_pay_from) AS median_offer_from,
       median(prevailing_wage) AS median_stated_pw,
       median(schedule_fte2080_annual_scenario) AS median_schedule_fte2080_annual_scenario,
       count(*) FILTER (prevailing_wage < schedule_fte2080_annual_scenario)
         AS stated_below_schedule_fte2080_scenario
FROM atlas.lca_wage_comparison
WHERE soc7 = '15-1252' AND worksite_state = 'CA'
  AND county_norm = 'SANTA CLARA' AND wage_year_asof = '2025-26'
  AND comparison_status = 'inferred_benchmark'
  AND wage_unit_of_pay = 'Year' AND pw_unit_of_pay = 'Year'
GROUP BY 1 ORDER BY pw_wage_level;
