#!/usr/bin/env python3
"""Status transition measurement (v0.1.0 rule vs v0.2.0 rule), grouped form.

Since v0.3.0 this runs examples/transition_measurement_grouped.sql — the
independently audited method (2026-12-23 audit, section 5):

* BOTH status rules are computed on the SAME input rows. No join key is
  used — LCA case numbers repeat across fiscal years (6,809,483 distinct of
  7,413,154 H-1B release rows), so a case_number pairing (or any physical-
  position pairing) is wrong and is refused here.
* Identical rule inputs are collapsed first with count(*) multiplicities
  (7,413,154 rows -> 1,362,230 groups), both CASE rules are evaluated once
  per group, and counts are re-expanded by the carried multiplicity. This
  replaces the earlier per-row streamed COPY (archived in git history),
  produces identical cells, and runs in a fraction of the memory.
* BOTH denominators are always reported together: disclosure release rows
  (7,413,154) and latest records (6,809,483).

Verified result on the v0.3.0 pins (identical on the prior c2c05813 pin —
the repin changes no cell; see evidence/transition-matrix-replays.json).

What "exact" means — support, not compliance: a modeled->exact transition
says the filing's own stated OES wage year supports the year the modeled
scenario assumed. It is evidence about the wage YEAR, not proof the offered
or stated wage complied with the schedule wage; geography, schedule family
and eligibility still need their own checks. Of 1,540,773 modeled->exact
release rows (1,452,549 latest), exactly ONE changed schedule vintage and
level wage.

Usage: DOL_DB=... OFLC_DB=... python examples/repin_status_measurement.py [out.json]
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent.parent


def main() -> int:
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "evidence" / "repin-status-measurement.json"
    manifest = json.loads((HERE / "manifest.json").read_text())
    dol = os.environ.get("DOL_DB", manifest["dependencies"]["dol-visas"]["attach_url"])
    oflc = os.environ.get("OFLC_DB", manifest["dependencies"]["oflc-wages"]["attach_url"])
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{os.environ.get('ATLAS_MEM', '3100MB')}'; SET threads=3;")
    tmp = os.environ.get("ATLAS_TMP", "/tmp")
    con.execute(f"SET temp_directory='{tmp}/duckdb_tmp';")
    con.execute("SET max_temp_directory_size='1500MB';")
    con.execute("SET preserve_insertion_order=false;")
    if dol.startswith("http") or oflc.startswith("http"):
        con.execute("INSTALL httpfs; LOAD httpfs;")
    con.execute(f"ATTACH '{dol}' AS dol (READ_ONLY)")
    con.execute(f"ATTACH '{oflc}' AS oflc (READ_ONLY)")
    con.execute((HERE / "examples" / "transition_measurement_grouped.sql").read_text())

    detail = con.execute("SELECT * FROM shifts ORDER BY 1,2,3,4").fetchall()
    matrix = con.execute("""
        SELECT old_status, new_status, sum(n) AS release_rows,
               sum(n) FILTER (WHERE is_latest) AS latest_rows,
               sum(switched_vintage) AS changes_of_window,
               sum(price_changed) AS changes_of_schedule_wage
        FROM shifts GROUP BY 1,2 ORDER BY 1,2""").fetchall()
    totals = con.execute(
        "SELECT sum(n), sum(n) FILTER (WHERE is_latest) FROM shifts").fetchone()
    result = {
        "pins": {"dol-visas": dol, "oflc-wages": oflc},
        "engine": duckdb.__version__,
        "method": "grouped-with-multiplicity; both rules on the same input rows; "
                  "no case_number or positional pairing",
        "totals_presented_together": {
            "release_rows": totals[0], "latest_records": totals[1]},
        "columns_detail": ["fiscal_year", "is_latest", "old_status", "new_status",
                           "n", "switched_vintage", "price_changed"],
        "detail": detail,
        "columns_matrix": ["old_status", "new_status", "release_rows", "latest_rows",
                           "changes_of_window", "changes_of_schedule_wage"],
        "matrix": matrix,
        "caution": "modeled->exact = the stated year SUPPORTS the modeled year; "
                   "evidence about the wage YEAR, not proof of wage-level compliance",
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, default=str) + "\n")
    print(json.dumps(result["totals_presented_together"], default=str))
    for row in matrix:
        print(f"  {row[0]:>20} -> {row[1]:<20} release={row[2]:,} latest={row[3]:,}")
    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
