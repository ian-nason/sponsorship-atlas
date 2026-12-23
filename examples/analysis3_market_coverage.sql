-- Analysis 3: local labor-market comparison with EXPLICIT matched coverage.
-- The OEWS market benchmark is BLOCKED (BLS 403 to plain clients on all four
-- official endpoints, 2026-12-22; see README "Blocked sources"), so (d) is
-- carried as a labeled unavailable column. The coverage accounting below is
-- the deliverable: inclusion counts, unmatched counts, value-weighted
-- coverage, and real unmatched cases — nothing leaves the denominator.

-- 3a. statewide coverage of the schedule match for one market:
--     all H-1B LCA filings with CA worksites, wage year 2025-26
SELECT comparison_status, count(*) AS filings,
       round(count(*) * 100.0 / sum(count(*)) OVER (), 2) AS pct_of_filings,
       sum(total_worker_positions) AS positions_requested_sum_not_people,
       round(sum(coalesce(total_worker_positions, 0)) * 100.0
             / sum(sum(coalesce(total_worker_positions, 0))) OVER (), 2)
         AS pct_position_weighted,
       CAST(NULL AS DOUBLE) AS oews_market_wage_BLOCKED_BLS_403_20261222
FROM atlas.lca_wage_comparison
WHERE worksite_state = 'CA' AND wage_year_asof = '2025-26'
GROUP BY 1 ORDER BY filings DESC;

-- 3b. why the non-comparable are non-comparable (the real unmatched cases)
SELECT comparison_reason, count(*) AS filings
FROM atlas.lca_wage_comparison
WHERE worksite_state = 'CA' AND wage_year_asof = '2025-26'
  AND comparison_status != 'inferred_benchmark'
GROUP BY 1 ORDER BY filings DESC;

-- 3c. concrete unmatched examples (verbatim worksites, no fixing-up)
SELECT case_number, worksite_city, worksite_county, soc_code_raw,
       comparison_status, comparison_reason
FROM atlas.lca_wage_comparison
WHERE worksite_state = 'CA' AND wage_year_asof = '2025-26'
  AND comparison_status = 'unavailable'
ORDER BY case_number LIMIT 10;

-- 3d. local market slice where comparison IS possible: stated PW by level vs
--     the modeled schedule, per county, with filing counts shown
SELECT county_norm, pw_wage_level, count(*) AS comparable_filings,
       median(schedule_wage_at_level) AS schedule_hourly_median,
       count(DISTINCT soc7) AS socs
FROM atlas.lca_wage_comparison
WHERE worksite_state = 'CA' AND wage_year_asof = '2025-26'
  AND comparison_status = 'inferred_benchmark'
  AND schedule_label IS NULL   -- hourly-published schedule rows only
GROUP BY 1, 2
HAVING comparable_filings >= 500
ORDER BY comparable_filings DESC LIMIT 15;
