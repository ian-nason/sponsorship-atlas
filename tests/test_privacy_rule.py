#!/usr/bin/env python3
"""Privacy fixture test (binding rule, v0.3.0).

DOL's public PW disclosure file has employer point-of-contact, employer phone,
tax-identifier (FEIN) and agent/attorney contact columns. The pinned dol-pwd
release leaves them out, and they must never appear in recipes, examples,
evidence, or any committed output of this package (they may be named in tests -
this file - and in the dol-pwd builder's own documentation).

It also fails if the manifest or the attach recipe pins a dol-pwd release that
still has those columns.

This test fails if any scanned file references one of the forbidden column
identifiers. Scanned: recipes/, examples/, evidence/ and the repo root
(README.md included; the README states the rule without naming columns).

Run: python tests/test_privacy_rule.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent

FORBIDDEN = [
    "employer_poc_",          # all point-of-contact name/address/phone/email columns
    "employer_phone",
    "employer_extension",
    "employer_fein",
    "lawfirm_business_fein",
    "agent_attorney_",        # all agent/attorney name/contact columns
]

# dol-pwd revisions published with the contact and tax columns
OLD_PWD_PINS = ["12be447ddce92c4e86d54a76046eaf77181ec3a6"]

SCAN_DIRS = ["recipes", "examples", "evidence"]
SCAN_EXT = {".sql", ".py", ".r", ".md", ".json", ".csv", ".txt", ".yaml", ".yml"}


def main() -> int:
    targets = [p for d in SCAN_DIRS for p in sorted((HERE / d).rglob("*"))
               if p.is_file() and p.suffix.lower() in SCAN_EXT]
    targets += [p for p in sorted(HERE.glob("*")) if p.is_file() and p.suffix.lower() in SCAN_EXT]
    fail = 0
    pat = re.compile("|".join(re.escape(t) for t in FORBIDDEN), re.IGNORECASE)
    for p in targets:
        text = p.read_text(errors="replace")
        for i, line in enumerate(text.splitlines(), 1):
            m = pat.search(line)
            if m:
                print(f"FAIL  {p.relative_to(HERE)}:{i} references forbidden field '{m.group(0)}'")
                fail = 1
    pinned = json.loads((HERE / "manifest.json").read_text())["dependencies"]["dol-pwd"]
    attach = (HERE / "recipes" / "00_attach.sql").read_text()
    if pinned["revision"] not in attach or pinned["revision"] not in pinned["attach_url"]:
        print("FAIL  the manifest and recipes/00_attach.sql pin different dol-pwd revisions")
        fail = 1
    for old in OLD_PWD_PINS:
        if old in attach or old in (pinned["revision"], pinned["attach_url"]):
            print(f"FAIL  dol-pwd {old[:8]} still has the contact and tax columns")
            fail = 1
    print(f"scanned {len(targets)} files")
    print("ALL PASS" if fail == 0 else "FAILURES PRESENT")
    return fail


if __name__ == "__main__":
    sys.exit(main())
