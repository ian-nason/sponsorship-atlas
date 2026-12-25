#!/usr/bin/env python3
"""Repin measurement (v0.1.0 -> v0.2.0 on the repaired dol-visas pin).

Single-pass design: the v0.2.0 view carries every column the archived
v0.1.0 status CASE reads (received_date, wage_year_asof, soc7, county_norm,
resolved_areas, multi_site_unresolved, geo_lvl, pw_wage_level,
schedule_wage_at_level, level1, pw_other_source, pw_survey_name), so the
v1 status is recomputed verbatim on the SAME row and cross-tabulated with
the v2 status. No join key is needed — LCA case numbers repeat across
fiscal years (6,809,483 distinct of 7,413,154 H-1B rows), which is why a
case_number join was refused by the first version of this script.

The v0.1.0 recipe never reads pw_oes_year, so v1-on-old-pin equals
v1-on-repaired-pin row for row (the repair populated pw_oes_year and
changed no column the recipes read — audit repair item 2); the matrix
therefore isolates the recipe upgrade on repaired data.

Reports: full v1->v2 transition matrix, exact/modeled counts before/after,
previously-inferred-now-exact, stated-year availability.

Usage: DOL_DB=... OFLC_DB=... python examples/repin_status_measurement.py [out.json]
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent.parent

V1_STATUS = """
  CASE
    WHEN received_date IS NULL THEN 'unavailable'
    WHEN wage_year_asof < '2021-22' OR wage_year_asof > '2026-27' THEN 'unavailable'
    WHEN soc7 IS NULL THEN 'unavailable'
    WHEN county_norm = '' OR worksite_state IS NULL THEN 'unavailable'
    WHEN resolved_areas IS NULL THEN 'unavailable'
    WHEN multi_site_unresolved OR resolved_areas > 1 THEN 'ambiguous'
    WHEN geo_lvl IS NULL THEN 'unavailable'
    WHEN pw_wage_level IS NULL AND schedule_wage_at_level IS NULL THEN 'unavailable'
    WHEN pw_other_source IS NOT NULL OR pw_survey_name IS NOT NULL THEN 'alternative_source'
    WHEN schedule_wage_at_level IS NOT NULL OR level1 IS NOT NULL THEN 'inferred_benchmark'
    ELSE 'unavailable'
  END
"""


def main() -> int:
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "evidence" / "repin-status-measurement.json"
    manifest = json.loads((HERE / "manifest.json").read_text())
    dol = os.environ.get("DOL_DB", manifest["dependencies"]["dol-visas"]["attach_url"])
    oflc = os.environ.get("OFLC_DB", manifest["dependencies"]["oflc-wages"]["attach_url"])
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{os.environ.get('ATLAS_MEM', '3500MB')}'; SET threads=4;")
    tmp = os.environ.get("ATLAS_TMP", "/tmp")
    con.execute(f"SET temp_directory='{tmp}/duckdb_tmp';")
    con.execute("SET preserve_insertion_order=false;")
    if dol.startswith("http") or oflc.startswith("http"):
        con.execute("INSTALL httpfs; LOAD httpfs;")
    con.execute(f"ATTACH '{dol}' AS dol (READ_ONLY)")
    con.execute(f"ATTACH '{oflc}' AS oflc (READ_ONLY)")
    con.execute((HERE / "recipes" / "10_wage_comparison.sql").read_text())

    # Stream to parquet (the pattern that is proven to complete over this
    # view); a CREATE TEMP TABLE materialization of the same SELECT
    # spill-looped for hours under the lane memory cap and was abandoned.
    mpq = f"{tmp}/repin_matrix.parquet"
    con.execute(f"""
        COPY (
        SELECT {V1_STATUS} AS v1_status, comparison_status AS v2_status,
               pw_oes_year IS NOT NULL AS stated_present,
               wage_year_stated IS NOT NULL AS stated_parseable,
               fiscal_year
        FROM atlas.lca_wage_comparison) TO '{mpq}' (FORMAT PARQUET)""")
    con.close()
    con = duckdb.connect()
    con.execute("SET memory_limit='1500MB'; SET threads=4;")
    con.execute(f"CREATE VIEW m AS SELECT * FROM '{mpq}'")
    n, = con.execute("SELECT COUNT(*) FROM m").fetchone()
    matrix = con.execute("""
        SELECT v1_status, v2_status, COUNT(*) FROM m
        GROUP BY 1, 2 ORDER BY 3 DESC""").fetchall()
    dist1 = dict(con.execute("SELECT v1_status, COUNT(*) FROM m GROUP BY 1").fetchall())
    dist2 = dict(con.execute("SELECT v2_status, COUNT(*) FROM m GROUP BY 1").fetchall())
    inferred_to_exact, = con.execute(
        "SELECT COUNT(*) FROM m WHERE v1_status='inferred_benchmark' AND v2_status='exact'").fetchone()
    stated = con.execute("""
        SELECT COUNT(*), COUNT(*) FILTER (WHERE stated_present),
               COUNT(*) FILTER (WHERE stated_parseable) FROM m""").fetchone()
    by_fy = con.execute("""
        SELECT fiscal_year,
               COUNT(*) FILTER (WHERE v2_status='exact') AS exact,
               COUNT(*) FILTER (WHERE v2_status='inferred_benchmark') AS inferred,
               COUNT(*) AS filings
        FROM m GROUP BY 1 ORDER BY 1""").fetchall()
    result = {
        "pins": manifest["dependencies"],
        "design_note": "single-pass: v0.1.0 status CASE recomputed verbatim on each v0.2.0 row; "
                       "no case_number join (case numbers repeat across fiscal years: "
                       "6,809,483 distinct of 7,413,154 H-1B rows)",
        "filings_compared": n,
        "exact_count_before": dist1.get("exact", 0),
        "exact_count_after": dist2.get("exact", 0),
        "modeled_count_before": dist1.get("inferred_benchmark", 0),
        "modeled_count_after": dist2.get("inferred_benchmark", 0),
        "previously_inferred_now_exact": inferred_to_exact,
        "status_distribution_v1": dist1,
        "status_distribution_v2": dist2,
        "transition_matrix": [{"v1": a, "v2": b, "filings": c} for a, b, c in matrix],
        "stated_year": {"filings": stated[0], "pw_oes_year_present": stated[1],
                        "parseable_clean_july_june": stated[2]},
        "exact_by_fiscal_year": [{"fiscal_year": f, "exact": e, "inferred": i, "filings": t}
                                 for f, e, i, t in by_fy],
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in (
        "filings_compared", "exact_count_before", "exact_count_after",
        "modeled_count_before", "modeled_count_after", "previously_inferred_now_exact")}, indent=2))
    for row in result["transition_matrix"]:
        if row["v1"] != row["v2"]:
            print(f"  {row['v1']:>20} -> {row['v2']:<20} {row['filings']:,}")
    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
