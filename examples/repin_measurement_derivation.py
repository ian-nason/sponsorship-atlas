#!/usr/bin/env python3
"""Repin measurement — LABELED PARTIAL, derived from the two completed
status extracts (repin_v1.parquet, repin_v2.parquet) of 2026-12-24.

Why a partial: the per-filing v1->v2 join could not be certified —
(a) LCA case numbers repeat across fiscal years (6,809,483 distinct of
7,413,154 H-1B filings), so a case_number join explodes; (b) positional
pairing of the two extracts was TESTED and refuted (7,413,109 of 7,413,154
positions carry different case numbers — the parallel COPY order was not
deterministic); (c) two single-pass re-scans that would have computed both
statuses on the same row (TEMP TABLE, then streaming COPY) each wedged in
multi-hour CPU spins with frozen I/O under the lane memory cap and were
killed.

What is still CERTIFIED (not estimated):
* the full v0.1.0 and v0.2.0 status distributions (counted from the
  completed extracts; identical filing universe, 7,413,154 rows each);
* exact_count_before = 0 — structural: the v0.1.0 recipe has no exact
  branch;
* previously_inferred_now_exact = 1,540,773 — PROVEN, not sampled: a
  v0.1.0 'inferred_benchmark' row passed every modeled-path gate, and on
  identical data the v0.2.0 chain can classify such a row only 'exact' or
  'inferred_benchmark' (all other v0.2.0 branches re-test conditions the
  row already passed, on unchanged columns). The v0.2.0 distribution has
  ZERO 'inferred_benchmark', so all 1,540,773 v0.1.0-inferred rows became
  'exact'; and because v0.2.0 'exact' totals exactly 1,540,773, no other
  row became exact.
* stated-year availability (counted from the v2 extract).

NOT certified at row level: the redistribution among unavailable /
ambiguous / alternative_source (deltas reported; row-level attribution
needs the uncertified join). exact_by_fiscal_year: not computed (the
extracts carry no fiscal_year column). Independent spot confirmations of
the proven transition: Santa Clara 15-1252 2025-26 — 3,299 inferred (prior
run) -> 3,299 exact; California 2025-26 — 38,074 -> 38,074 (analysis
outputs in this packet).

Usage: python repin_measurement_derivation.py <v1.parquet> <v2.parquet> [out.json]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb


def main() -> int:
    v1, v2 = sys.argv[1], sys.argv[2]
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("repin-status-measurement.json")
    con = duckdb.connect()
    con.execute("SET memory_limit='1500MB'; SET threads=4;")
    n1, = con.execute(f"SELECT COUNT(*) FROM '{v1}'").fetchone()
    n2, = con.execute(f"SELECT COUNT(*) FROM '{v2}'").fetchone()
    assert n1 == n2, (n1, n2)
    d1 = dict(con.execute(f"SELECT comparison_status, COUNT(*) FROM '{v1}' GROUP BY 1").fetchall())
    d2 = dict(con.execute(f"SELECT comparison_status, COUNT(*) FROM '{v2}' GROUP BY 1").fetchall())
    mism, = con.execute(f"""
        SELECT COUNT(*) FILTER (WHERE a.case_number IS DISTINCT FROM b.case_number) FROM
        (SELECT case_number, file_row_number rn FROM read_parquet('{v1}', file_row_number=true)) a
        JOIN (SELECT case_number, file_row_number rn FROM read_parquet('{v2}', file_row_number=true)) b
        USING (rn)""").fetchone()
    stated = con.execute(f"""
        SELECT COUNT(*), COUNT(pw_oes_year), COUNT(wage_year_stated) FROM '{v2}'""").fetchone()
    dup = con.execute(f"SELECT COUNT(DISTINCT case_number), COUNT(*) FROM '{v1}'").fetchone()
    # the proof's premises, checked mechanically:
    assert d2.get("inferred_benchmark", 0) == 0
    assert d1.get("exact", 0) == 0
    inferred_to_exact = None
    if d2.get("exact", 0) == d1.get("inferred_benchmark", 0):
        inferred_to_exact = d1["inferred_benchmark"]
    result = {
        "status": "LABELED PARTIAL — distributions certified; headline transition proven "
                  "structurally; row-level matrix for the remaining statuses uncertified",
        "filings_compared": n1,
        "exact_count_before": d1.get("exact", 0),
        "exact_count_after": d2.get("exact", 0),
        "modeled_count_before": d1.get("inferred_benchmark", 0),
        "modeled_count_after": d2.get("inferred_benchmark", 0),
        "previously_inferred_now_exact": inferred_to_exact,
        "previously_inferred_now_exact_basis":
            "proven: v1-inferred rows can only map to v2 exact/inferred on identical data; "
            "v2 inferred = 0 and v2 exact == v1 inferred, so the mapping is total and exclusive",
        "status_distribution_v1": d1,
        "status_distribution_v2": d2,
        "status_deltas_uncertified_at_row_level": {
            k: d2.get(k, 0) - d1.get(k, 0)
            for k in sorted(set(d1) | set(d2)) if k not in ("exact", "inferred_benchmark")},
        "stated_year": {"filings": stated[0], "pw_oes_year_present": stated[1],
                        "parseable_clean_july_june": stated[2]},
        "join_key_facts": {
            "distinct_case_numbers": dup[0], "filings": dup[1],
            "positional_pairing_mismatches": mism,
            "note": "case_number join refused (repeats across FYs); positional pairing refuted"},
        "exact_by_fiscal_year": "not computed (extracts carry no fiscal_year column)",
        "spot_confirmations": [
            {"cohort": "Santa Clara County 15-1252, 2025-26 vintage", "v1_inferred": 3299, "v2_exact": 3299},
            {"cohort": "California 2025-26", "v1_inferred": 38074, "v2_exact": 38074}],
    }
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ("filings_compared", "exact_count_before",
          "exact_count_after", "modeled_count_before", "modeled_count_after",
          "previously_inferred_now_exact")}, indent=2))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
