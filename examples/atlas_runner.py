#!/usr/bin/env python3
"""Shared runner: attach pinned catalogs, build atlas views, run an analysis.

Environment:
  DOL_DB  — path or URL of dol_visas.duckdb  (default: pinned HF URL from manifest.json)
  OFLC_DB — path or URL of oflc_wages.duckdb (default: pinned HF URL from manifest.json)
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent.parent


def connect() -> duckdb.DuckDBPyConnection:
    manifest = json.loads((HERE / "manifest.json").read_text())
    dol = os.environ.get("DOL_DB", manifest["dependencies"]["dol-visas"]["attach_url"])
    oflc = os.environ.get("OFLC_DB", manifest["dependencies"]["oflc-wages"]["attach_url"])
    con = duckdb.connect()
    if dol.startswith("http") or oflc.startswith("http"):
        con.execute("INSTALL httpfs; LOAD httpfs;")
    con.execute(f"ATTACH '{dol}' AS dol (READ_ONLY)")
    con.execute(f"ATTACH '{oflc}' AS oflc (READ_ONLY)")
    for f in ("10_wage_comparison.sql", "20_perm_comparison.sql", "30_employer_views.sql"):
        con.execute((HERE / "recipes" / f).read_text())
    return con


def run_sql_file(con, name: str):
    sql = (HERE / "examples" / name).read_text()
    stmts = []
    for raw in sql.split(";\n"):
        body = "\n".join(l for l in raw.splitlines() if not l.strip().startswith("--")).strip()
        if body:
            stmts.append(body)
    for stmt in stmts:
        res = con.execute(stmt)
        try:
            df = res.fetch_df()
        except Exception:
            continue
        if len(df):
            print(df.to_string(index=False, max_rows=60))
            print()
