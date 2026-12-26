#!/usr/bin/env python3
"""Fixture tests for the sponsorship-atlas comparison recipes.

Builds tiny in-memory `dol` and `oflc` catalogs with the real column names,
runs recipes/10_wage_comparison.sql and 20_perm_comparison.sql verbatim, and
checks the binding boundary cases from the lane brief:
annual, hourly, weekly, biweekly, monthly units; missing high bound; zero
wage; reversed range; July boundary; out-of-scope dates; multi-site;
town-split ambiguity; High Wage schedule rows; survey-source PW.

Run: python tests/test_comparison_logic.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent.parent
FAIL = 0


def check(name, cond, detail=""):
    global FAIL
    print(f"{'PASS' if cond else 'FAIL'}  {name}  {detail}")
    if not cond:
        FAIL = 1


def main() -> int:
    con = duckdb.connect()
    con.execute("ATTACH ':memory:' AS dol; ATTACH ':memory:' AS oflc;")
    con.execute("""
      CREATE TABLE dol.lca (
        case_number VARCHAR, fiscal_year INT, is_latest BOOLEAN, visa_class VARCHAR, case_status VARCHAR,
        received_date DATE, decision_date DATE, begin_date DATE, end_date DATE,
        employer_name VARCHAR, employer_state VARCHAR, soc_code VARCHAR,
        job_title VARCHAR, full_time_position VARCHAR,
        wage_rate_of_pay_from DOUBLE, wage_rate_of_pay_to DOUBLE, wage_unit_of_pay VARCHAR,
        prevailing_wage DOUBLE, pw_unit_of_pay VARCHAR, pw_wage_level VARCHAR,
        pw_wage_source VARCHAR, pw_other_source VARCHAR, pw_survey_name VARCHAR,
        pw_oes_year VARCHAR,
        worksite_city VARCHAR, worksite_county VARCHAR, worksite_state VARCHAR,
        worksite_postal_code VARCHAR, total_worker_positions INT, total_worksite_locations INT)
    """)
    con.execute("""
      CREATE TABLE dol.perm (
        case_number VARCHAR, fiscal_year INT, case_status VARCHAR,
        received_date DATE, decision_date DATE,
        employer_name VARCHAR, employer_state VARCHAR, soc_code VARCHAR, job_title VARCHAR,
        wage_offer_from DOUBLE, wage_offer_to DOUBLE, wage_offer_unit_of_pay VARCHAR,
        pw_wage DOUBLE, pw_unit_of_pay VARCHAR, pw_level VARCHAR, pw_determination_date DATE,
        worksite_city VARCHAR, worksite_county VARCHAR, worksite_state VARCHAR,
        worksite_postal_code VARCHAR)
    """)
    con.execute("""
      CREATE TABLE oflc.schedule_wages (
        wage_year VARCHAR, edition DATE, effective_from DATE, effective_to DATE,
        schedule_family VARCHAR, area VARCHAR, soc_code VARCHAR, geo_lvl VARCHAR,
        level1 DECIMAL(12,2), level2 DECIMAL(12,2), level3 DECIMAL(12,2),
        level4 DECIMAL(12,2), average DECIMAL(12,2), label VARCHAR,
        label_column_present BOOLEAN, source_file VARCHAR, source_line BIGINT)
    """)
    con.execute("""
      CREATE TABLE oflc.geography (
        wage_year VARCHAR, edition DATE, valid_from DATE, valid_to DATE,
        area VARCHAR, area_name VARCHAR, state_ab VARCHAR, state VARCHAR,
        county_town_name VARCHAR, source_line BIGINT)
    """)

    # fixture geography: CA Santa Clara unique; CT Fairfield town-split (2 areas)
    con.execute("""
      INSERT INTO oflc.geography VALUES
      ('2025-26','2025-08-01','2025-07-01','2026-06-30','41940','San Jose','CA','California','Santa Clara County',1),
      ('2025-26','2025-08-01','2025-07-01','2026-06-30','71950','Bridgeport A','CT','Connecticut','Fairfield County',2),
      ('2025-26','2025-08-01','2025-07-01','2026-06-30','73450','Bridgeport B','CT','Connecticut','Fairfield County',3),
      ('2024-25','2024-07-01','2024-07-01','2025-06-30','41940','San Jose','CA','California','Santa Clara County',1)
    """)
    # fixture schedule: hourly row, Annual Wage row, High Wage row
    con.execute("""
      INSERT INTO oflc.schedule_wages VALUES
      ('2025-26','2025-08-01','2025-07-01','2026-06-30','ALC','41940','15-1252','1',
        60.00, 70.00, 80.00, 90.00, 75.00, NULL, true,'ALC_Export.csv',1),
      ('2024-25','2024-07-01','2024-07-01','2025-06-30','ALC','41940','15-1252','1',
        55.00, 65.00, 75.00, 85.00, 70.00, NULL, true,'ALC_Export.csv',1),
      ('2025-26','2025-08-01','2025-07-01','2026-06-30','ALC','41940','25-1021','1',
        90000, 110000, 130000, 150000, 120000, 'Annual Wage', true,'ALC_Export.csv',2),
      ('2025-26','2025-08-01','2025-07-01','2026-06-30','ALC','41940','29-1215','1',
        NULL, NULL, NULL, NULL, 150.00, 'High Wage', true,'ALC_Export.csv',3)
    """)

    def lca(case, received, soc='15-1252.00', county='SANTA CLARA', state='CA',
            w_from=80.0, w_to=None, unit='Hour', pw=70.0, pw_unit='Hour', level='II',
            other_source=None, survey=None, sites=1, oes_year=None):
        con.execute("INSERT INTO dol.lca VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    [case, 2026, True, 'H-1B', 'Certified', received, None, None, None,
                     'ACME', 'CA', soc, 'SWE', 'Y',
                     w_from, w_to, unit, pw, pw_unit, level,
                     None, other_source, survey, oes_year,
                     'City', county, state, '95000', 1, sites])

    import datetime as dt
    D = dt.date
    lca('OK-HOURLY',   D(2025, 8, 15))                                        # inferred_benchmark, level II -> 70.00
    lca('JULY-EDGE-A', D(2025, 7, 1))                                          # July 1 -> wage year 2025-26
    lca('JULY-EDGE-B', D(2025, 6, 30))                                         # June 30 -> wage year 2024-25 -> level2 65.00
    lca('ANNUAL',      D(2025, 9, 1), soc='25-1021.00', unit='Year', w_from=100000.0, pw_unit='Year')
    lca('WEEKLY',      D(2025, 9, 1), unit='Week', w_from=3000.0)
    lca('BIWEEKLY',    D(2025, 9, 1), unit='Bi-Weekly', w_from=6000.0)
    lca('MONTHLY',     D(2025, 9, 1), unit='Month', w_from=13000.0)
    lca('NOHIGH',      D(2025, 9, 1), w_to=None)                               # missing high bound stays NULL
    lca('ZERO',        D(2025, 9, 1), w_from=0.0)                              # zero kept verbatim
    lca('REVERSED',    D(2025, 9, 1), w_from=90.0, w_to=60.0)                  # reversed range kept verbatim
    lca('OUTSCOPE',    D(2019, 3, 1))                                          # out-of-scope date
    lca('NODATE',      None)
    lca('MULTISITE',   D(2025, 9, 1), sites=3)
    lca('TOWNSPLIT',   D(2025, 9, 1), county='FAIRFIELD', state='CT')
    lca('SURVEY',      D(2025, 9, 1), other_source='Survey', survey='WTW')
    lca('NOLEVEL',     D(2025, 9, 1), level=None)
    lca('HIGHWAGE',    D(2025, 9, 1), soc='29-1215.00', level='II')            # schedule row is High Wage
    lca('BADCOUNTY',   D(2025, 9, 1), county='NOWHERE')
    lca('NOSCHED',     D(2025, 9, 1), soc='99-9999.00')                      # no ALC row for area x SOC
    lca('E3-SEP',      D(2025, 9, 1))
    con.execute("UPDATE dol.lca SET visa_class='E-3 Australian' WHERE case_number='E3-SEP'")
    # v0.2.0 exact-status cases (filing's own stated OES year)
    lca('EXACT',       D(2025, 9, 1), oes_year='7/1/2024 - 6/30/2025')    # stated 2024-25 -> level2 65.00
    lca('STATEDBAD',   D(2025, 9, 1), oes_year='2018')                    # bare year: never guessed
    lca('STATEDIFR',   D(2025, 9, 1), oes_year='10/08/2020 - 6/30/2021')  # vacated IFR window: not clean
    lca('STATEDNOROW', D(2025, 9, 1), oes_year='7/1/2022 - 6/30/2023')    # parses, no 2022-23 fixture row
    lca('STATEDSURV',  D(2025, 9, 1), oes_year='7/1/2024 - 6/30/2025',
        other_source='Survey', survey='WTW')                              # claimed source wins
    lca('STATEDNOLVL', D(2025, 9, 1), oes_year='7/1/2024 - 6/30/2025', level=None)
    # v0.3.0 dual denominators: a superseded (is_latest=false) release row of the
    # same filing must count in `filings` but not in `latest_filings`.
    con.execute("""INSERT INTO dol.lca
        SELECT case_number, fiscal_year, FALSE, visa_class, case_status,
               received_date, decision_date, begin_date, end_date,
               employer_name, employer_state, soc_code, job_title, full_time_position,
               wage_rate_of_pay_from, wage_rate_of_pay_to, wage_unit_of_pay,
               prevailing_wage, pw_unit_of_pay, pw_wage_level,
               pw_wage_source, pw_other_source, pw_survey_name, pw_oes_year,
               worksite_city, worksite_county, worksite_state, worksite_postal_code,
               total_worker_positions, total_worksite_locations
        FROM dol.lca WHERE case_number='OK-HOURLY'""")

    for f in ("10_wage_comparison.sql", "20_perm_comparison.sql"):
        con.execute((HERE / "recipes" / f).read_text())

    rows = {r[0]: r for r in con.execute("""
        SELECT case_number, comparison_status, comparison_reason,
               wage_year_asof, schedule_wage_at_level,
               offer_from_fte2080_annual_scenario, schedule_fte2080_annual_scenario,
               wage_rate_of_pay_from, wage_rate_of_pay_to,
               wage_year_stated, schedule_wage_at_level_stated, wage_year_used
        FROM atlas.lca_wage_comparison""").fetchall()}

    g = rows.get
    check("H-1B only (E-3 excluded)", "E3-SEP" not in rows)
    check("hourly inferred_benchmark", g("OK-HOURLY")[1] == "inferred_benchmark", g("OK-HOURLY"))
    check("hourly level II = 70.00", float(g("OK-HOURLY")[4]) == 70.0)
    check("hourly fte2080 scenario", float(g("OK-HOURLY")[5]) == 80.0 * 2080)
    check("July 1 -> 2025-26", g("JULY-EDGE-A")[3] == "2025-26")
    check("June 30 -> 2024-25, level2 65", g("JULY-EDGE-B")[3] == "2024-25"
          and float(g("JULY-EDGE-B")[4]) == 65.0)
    check("annual schedule no fte2080 on schedule side", g("ANNUAL")[6] is None
          and float(g("ANNUAL")[4]) == 110000.0)
    check("annual offer no fte2080 (unit Year)", g("ANNUAL")[5] is None)
    for c in ("WEEKLY", "BIWEEKLY", "MONTHLY"):
        check(f"{c.lower()} unit: no silent conversion", g(c)[5] is None and g(c)[1] == "inferred_benchmark")
    check("missing high bound stays NULL", g("NOHIGH")[8] is None and g("NOHIGH")[1] == "inferred_benchmark")
    check("zero wage kept verbatim", float(g("ZERO")[7]) == 0.0)
    check("reversed range kept verbatim", float(g("REVERSED")[7]) == 90.0
          and float(g("REVERSED")[8]) == 60.0)
    check("out-of-scope date unavailable", g("OUTSCOPE")[1] == "unavailable"
          and "outside covered wage years" in g("OUTSCOPE")[2])
    check("missing date unavailable", g("NODATE")[1] == "unavailable")
    check("multi-site ambiguous", g("MULTISITE")[1] == "ambiguous"
          and "primary" in g("MULTISITE")[2])
    check("town-split ambiguous", g("TOWNSPLIT")[1] == "ambiguous"
          and "multiple wage areas" in g("TOWNSPLIT")[2])
    check("survey PW alternative_source", g("SURVEY")[1] == "alternative_source")
    check("missing level named scenario", g("NOLEVEL")[1] == "unavailable"
          and "levels I-IV" in g("NOLEVEL")[2])
    check("High Wage row: level NULL, labeled", g("HIGHWAGE")[4] is None
          and "no leveled wage" in g("HIGHWAGE")[2])
    check("unknown county unavailable", g("BADCOUNTY")[1] == "unavailable"
          and "not found" in g("BADCOUNTY")[2])
    check("no schedule row unavailable", g("NOSCHED")[1] == "unavailable"
          and "no ALC schedule row" in g("NOSCHED")[2])

    # v0.2.0 exact-status cases
    check("stated year -> exact at 2024-25 level2 65",
          g("EXACT")[1] == "exact" and g("EXACT")[9] == "2024-25"
          and float(g("EXACT")[10]) == 65.0 and g("EXACT")[11] == "2024-25",
          g("EXACT"))
    check("exact keeps the modeled as-of column too (2025-26 level2 70)",
          g("EXACT")[3] == "2025-26" and float(g("EXACT")[4]) == 70.0)
    check("bare stated year never guessed -> inferred, reason says not clean",
          g("STATEDBAD")[1] == "inferred_benchmark" and "not a clean" in g("STATEDBAD")[2]
          and g("STATEDBAD")[9] is None)
    check("IFR window stated year not clean -> inferred",
          g("STATEDIFR")[1] == "inferred_benchmark" and "not a clean" in g("STATEDIFR")[2])
    check("stated year without schedule row in own vintage -> inferred, labeled",
          g("STATEDNOROW")[1] == "inferred_benchmark"
          and "did not" in g("STATEDNOROW")[2] and g("STATEDNOROW")[9] == "2022-23")
    check("claimed survey source beats stated year",
          g("STATEDSURV")[1] == "alternative_source")
    check("stated year without level cannot be exact",
          g("STATEDNOLVL")[1] == "unavailable" and "levels I-IV" in g("STATEDNOLVL")[2])
    check("wage_year_used falls back to as-of when not exact",
          g("STATEDNOROW")[11] == "2025-26" and g("OK-HOURLY")[11] == "2025-26")

    # v0.3.0: both denominators always together, release rows vs latest records
    tot = con.execute(
        "SELECT sum(filings), sum(latest_filings) FROM atlas.comparable_filing_counts").fetchone()
    check("dual denominators: release rows = latest + superseded",
          int(tot[0]) == int(tot[1]) + 1, tot)
    ok2 = con.execute("""SELECT count(*), count(*) FILTER (WHERE is_latest)
        FROM atlas.lca_wage_comparison WHERE case_number='OK-HOURLY'""").fetchone()
    check("superseded release row kept with is_latest=false", ok2 == (2, 1), ok2)

    # PERM: modern form without level -> ladder scenario + sensitivity year
    con.execute("""INSERT INTO dol.perm VALUES
      ('P-1', 2026, 'Certified', DATE '2025-09-01', DATE '2026-02-01',
       'ACME','CA','15-1252.00','SWE', 200000, NULL,'Year', 180000,'Year',
       NULL, NULL,'City','SANTA CLARA','CA','95000')""")
    perm = con.execute("""
        SELECT scenario_wage_year, scenario, comparison_status, comparison_reason, level2
        FROM atlas.perm_schedule_scenarios WHERE case_number='P-1'
        ORDER BY scenario_wage_year""").fetchall()
    check("PERM two scenario years (asof + adjacent)",
          [p[0] for p in perm] == ["2024-25", "2025-26"], perm)
    check("PERM ladder reason names missing level",
          all("no pw level" in p[3] for p in perm))
    check("PERM asof/sensitivity labels",
          {p[1] for p in perm} == {"asof received_date", "adjacent wage year (sensitivity)"})

    print("ALL PASS" if FAIL == 0 else "FAILURES PRESENT")
    return FAIL


if __name__ == "__main__":
    sys.exit(main())
