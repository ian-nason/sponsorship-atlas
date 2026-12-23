#!/usr/bin/env python3
"""Entry point for analysis 1: runs examples/analysis1_offers_vs_schedule.sql against the
pinned catalogs (see atlas_runner.connect for DOL_DB/OFLC_DB overrides)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from atlas_runner import connect, run_sql_file

if __name__ == "__main__":
    con = connect()
    run_sql_file(con, "analysis1_offers_vs_schedule.sql")
