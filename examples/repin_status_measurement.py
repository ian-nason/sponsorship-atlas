#!/usr/bin/env python3
"""Repin measurement (v0.1.0 -> v0.2.0 on the repaired dol-visas pin).

Runs the ARCHIVED v0.1.0 wage-comparison recipe and the v0.2.0 recipe against
the same attached catalogs (repaired dol-visas c2c05813 + oflc-wages 606d2a01),
joins per-filing statuses, and reports:

* the full v1 -> v2 status transition matrix (every change visible, including
  defect-shuffles between unavailable/ambiguous/alternative_source caused by
  the reordered gate chain, reported as what they are);
* exact_count_before (v0.1.0 has no exact branch: structurally 0 — the prior
  published run also reported 0), exact_count_after, modeled_count_after;
* stated-year availability: pw_oes_year populated / parseable / usable.

The v0.1.0 recipe does not read pw_oes_year at all, so v1-on-old-pin equals
v1-on-repaired-pin row for row (the repair populated pw_oes_year and changed
no column the recipes read — audit repair item 2); the matrix therefore
isolates the recipe upgrade on repaired data.

Usage: DOL_DB=... OFLC_DB=... python examples/repin_status_measurement.py [out.json]
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent.parent
TMP = os.environ.get("ATLAS_TMP", "/tmp")


def connect_pass(recipe_path: Path) -> duckdb.DuckDBPyConnection:
    manifest = json.loads((HERE / "manifest.json").read_text())
    dol = os.environ.get("DOL_DB", manifest["dependencies"]["dol-visas"]["attach_url"])
    oflc = os.environ.get("OFLC_DB", manifest["dependencies"]["oflc-wages"]["attach_url"])
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{os.environ.get('ATLAS_MEM', '2500MB')}'; SET threads=4;")
    con.execute(f"SET temp_directory='{TMP}/duckdb_tmp';")
    if dol.startswith("http") or oflc.startswith("http"):
        con.execute("INSTALL httpfs; LOAD httpfs;")
    con.execute(f"ATTACH '{dol}' AS dol (READ_ONLY)")
    con.execute(f"ATTACH '{oflc}' AS oflc (READ_ONLY)")
    con.execute(recipe_path.read_text())
    return con


def main() -> int:
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "evidence" / "repin-status-measurement.json"
    passes = {
        "v1": HERE / "recipes" / "archive" / "10_wage_comparison_v0.1.0.sql",
        "v2": HERE / "recipes" / "10_wage_comparison.sql",
    }
    for tag, recipe in passes.items():
        con = connect_pass(recipe)
        cols = "case_number, comparison_status" + (
            ", wage_year_stated, wage_year_used, pw_oes_year" if tag == "v2" else "")
        con.execute(f"COPY (SELECT {cols} FROM atlas.lca_wage_comparison) TO '{TMP}/repin_{tag}.parquet' (FORMAT PARQUET)")
        con.close()
        print(f"pass {tag} done")

    con = duckdb.connect()
    con.execute(f"SET memory_limit='2500MB'; SET temp_directory='{TMP}/duckdb_tmp';")
    con.execute(f"CREATE VIEW a AS SELECT * FROM '{TMP}/repin_v1.parquet'")
    con.execute(f"CREATE VIEW b AS SELECT * FROM '{TMP}/repin_v2.parquet'")
    n1, n2 = con.execute("SELECT (SELECT COUNT(*) FROM a), (SELECT COUNT(*) FROM b)").fetchone()
    assert n1 == n2, (n1, n2)
    d1, = con.execute("SELECT COUNT(DISTINCT case_number) FROM a").fetchone()
    assert d1 == n1, f"case_number not unique at filing grain ({d1} distinct of {n1}); matrix join would explode"
    matrix = con.execute("""
        SELECT a.comparison_status AS v1_status, b.comparison_status AS v2_status, COUNT(*) AS filings
        FROM a JOIN b USING (case_number)
        GROUP BY 1, 2 ORDER BY 3 DESC""").fetchall()
    dist1 = dict(con.execute("SELECT comparison_status, COUNT(*) FROM a GROUP BY 1").fetchall())
    dist2 = dict(con.execute("SELECT comparison_status, COUNT(*) FROM b GROUP BY 1").fetchall())
    stated = con.execute("""
        SELECT COUNT(*) AS filings,
               COUNT(pw_oes_year) AS stated_present,
               COUNT(wage_year_stated) AS stated_parseable,
               COUNT(*) FILTER (WHERE wage_year_used = wage_year_stated
                                AND wage_year_stated IS NOT NULL) AS stated_used
        FROM b""").fetchone()
    inferred_to_exact, = con.execute("""
        SELECT COUNT(*) FROM a JOIN b USING (case_number)
        WHERE a.comparison_status = 'inferred_benchmark' AND b.comparison_status = 'exact'""").fetchone()
    result = {
        "pins": json.loads((HERE / "manifest.json").read_text())["dependencies"],
        "filings_compared": n1,
        "exact_count_before": dist1.get("exact", 0),
        "exact_count_after": dist2.get("exact", 0),
        "modeled_count_before": dist1.get("inferred_benchmark", 0),
        "modeled_count_after": dist2.get("inferred_benchmark", 0),
        "previously_inferred_now_exact": inferred_to_exact,
        "status_distribution_v1": dist1,
        "status_distribution_v2": dist2,
        "transition_matrix": [
            {"v1": r[0], "v2": r[1], "filings": r[2]} for r in matrix],
        "stated_year": {"filings": stated[0], "pw_oes_year_present": stated[1],
                        "parseable_clean_july_june": stated[2], "used_for_exact_or_lookup": stated[3]},
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in (
        "filings_compared", "exact_count_before", "exact_count_after",
        "modeled_count_before", "modeled_count_after", "previously_inferred_now_exact")}, indent=2))
    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
