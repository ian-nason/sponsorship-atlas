#!/usr/bin/env python3
"""Privacy fixture test (binding rule, v0.3.0).

The dol-pwd dependency republishes DOL's public PW disclosure file, which
carries direct employer point-of-contact, employer phone, tax-identifier
(FEIN) and agent/attorney contact columns. Those fields are NOT necessary
for any atlas analysis and must never appear in recipes, examples, evidence,
or any committed output of this package (they may be named in tests - this
file - and in the dol-pwd builder's own documentation of the rule).

This test fails if any scanned file references one of the forbidden column
identifiers. Scanned: recipes/, examples/, evidence/ and the repo root
(README.md included; the README states the rule without naming columns).

Run: python tests/test_privacy_rule.py
"""
from __future__ import annotations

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
    print(f"scanned {len(targets)} files")
    print("ALL PASS" if fail == 0 else "FAILURES PRESENT")
    return fail


if __name__ == "__main__":
    sys.exit(main())
