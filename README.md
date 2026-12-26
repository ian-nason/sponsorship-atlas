# sponsorship-atlas

U.S. Employer Sponsorship & Wage Atlas: a **tested package of cross-catalog
SQL/Python/R recipes** over the pinned datapond releases
[`dol-visas`](https://huggingface.co/datasets/Nason/dol-visas-database) and
[`oflc-wages`](https://huggingface.co/datasets/Nason/oflc-wages-database).
Chosen over a derived data release on size grounds: the DOL database is
3.1 GB and is **not copied again**; the recipes attach the pinned revisions
read-only (`manifest.json` pins every dependency).

## The first useful result

For a selected worksite, occupation, period and wage level,
`atlas.lca_wage_comparison` (recipe 10) shows per filing:
(a) the reported offer range, (b) the filing's stated prevailing wage,
(c) the explicitly modeled OFLC schedule wage, and (d) the OEWS market wage —
**(d) is blocked**: BLS returned HTTP 403 to plain HTTP clients on all four
official endpoints on 2026-12-22 (see "Blocked sources"); it is carried as a
labeled unavailable comparison, never silently substituted — plus
`atlas.comparable_filing_counts`: how many filings are comparable and why
the others are not (status + reason per filing).

Every comparison link carries a status — `exact` / `inferred_benchmark` /
`alternative_source` / `ambiguous` / `unavailable` — plus a reason and the
original values. Since **v0.2.0** (first pinned to the repaired dol-visas
revision `c2c05813…`, which populates `pw_oes_year`), `exact` is reachable:
the schedule row is identified by the filing's own stated OES wage year.
"Exact" refers to the wage YEAR only — the ALC family, primary worksite,
SOC, level and their applicability are still taken from the filing or
assumed (audit caution, binding). Filings without a clean stated July–June
year keep the named modeled scenario *"wage year in effect on
received_date"* with July-1 boundary and adjacent-year sensitivity (recipe
20 shows the pattern). The v0.1.0 recipe is archived at
`recipes/archive/10_wage_comparison_v0.1.0.sql` as the reproducible
historical result against revision `0937b080…`;
`examples/repin_status_measurement.py` measures the v1→v2 status changes
with the audit-verified grouped method.

## v0.3.0: repin to the live dol-visas release (forward migration)

v0.3.0 pins dol-visas at the registry's live revision **`5b96f242…`**
(DOL's 2026-12-21 re-publication). What changed for recipe users moving
from the v0.2.0 pin `c2c05813…`: the re-publication **restored three PERM
columns on FY2024 (new form), FY2025 and FY2026 rows** —
`country_of_citizenship`, `foreign_worker_birth_country` and
`class_of_admission`; everything else the recipes read is
fingerprint-identical. Proven, not assumed: the full v0.1.0→v0.2.0 status
transition replay produces the **same 79** fiscal-year × latest ×
transition cells on both pins (`evidence/transition-matrix-replays.json`,
verified 2026-12-26 against the 2026-12-23 independent audit's published
cells). No LCA comparison output changes; PERM recipes gain the three
restored columns.

### Verified status-transition matrix (v0.1.0 rule → v0.2.0 rule)

Both status rules computed on the **same input rows** (grouped with
multiplicities; never paired on non-unique LCA case numbers or physical
position — binding method, `examples/transition_measurement_grouped.sql`).
Both denominators are always presented together: disclosure **release
rows** and **latest records** (one per case).

| v0.1.0 status | v0.2.0 status | Release rows | Latest records |
|---|---|---:|---:|
| Modeled benchmark | Exact wage year | 1,540,773 | 1,452,549 |
| Ambiguous | Alternative source | 24 | 23 |
| Ambiguous | Ambiguous | 1,157,175 | 1,086,831 |
| Unavailable | Alternative source | 233,949 | 208,021 |
| Unavailable | Ambiguous | 456,526 | 312,801 |
| Unavailable | Unavailable | 4,024,707 | 3,749,258 |
| **Total H-1B** | | **7,413,154** | **6,809,483** |

**Support, not compliance (binding reading).** A modeled→exact transition
means the filing's own stated OES wage year *supports* the year the
modeled scenario had assumed — it is better **evidence about the wage
YEAR**, and nothing more. It is not proof the offered or stated wage
complied with the schedule wage: geography, schedule family and
eligibility still need their own checks. Exactly **one** of the 1,540,773
modeled→exact release rows changed schedule vintage and level wage; for
every other row the stated year confirmed the modeled year's schedule
values.

## Binding modeling rules (enforced by tests)

* Worksite geography for wage comparisons; the disclosure carries only the
  PRIMARY worksite — filings reporting more sites are `ambiguous`, never
  multiplied across locations. An LCA is a filing, not a person/petition/hire.
* H-1B, H-1B1 and E-3 are never pooled; PERM is a separate program.
* No level-nearest-wage picking, no FY-label calendar inference, no EDC
  (educational) rates by employer-name guess, no gap presented as a legal
  finding. Money stays in source units; 2,080-hour annualization appears only
  as `*_fte2080_annual_scenario` columns.
* Town splits, ambiguous counties and unmatched rows stay in the denominator
  (`atlas.comparable_filing_counts`).

## Employer linkage: WITHHELD (documented decision)

The cross-source employer join is withheld in this release: the USCIS H-1B
Employer Data Hub (the only decision-side source) is hard-blocked for plain
HTTP clients (Akamai 403 on hub page, archive list, and direct file URLs,
2026-12-22T23:36Z; hub page re-tried and still 403 on 2026-12-26T17:28Z),
so an audited alias bridge cannot be built or tested, and FEIN-based
within-DOL joins must not ship as reversible keys. The archived FY2023
Data Hub CSV (33,332 rows, May-2023 modification date) is not sufficient
evidence of current coverage; only proven comparable current editions
would lift this withholding. Recipe 30 ships the independent employer-year
views for LCA and PERM instead, plus filing-year-vs-decision-year
marginals. No petition-to-LCA conversion rates, no applicant-level
inference.

## PWD tracking-reference links (validated subset only)

The dol-pwd dependency (pin `12be447d…`, FY2026 Q4 + FY2025 Q4 OFLC PW
disclosure) lets an LCA worksite cite its prevailing-wage determination via
`pw_tracking_number`. Tracking references are rarely populated (1,038 of
832,878 FY2026 Q4 LCA worksite rows), and a raw case-number match is NOT a
link: every candidate must pass **timing** (determination issued on or
before the LCA filing, LCA filed inside the PWD validity window) and
**uniqueness** (reference resolves to exactly one determination) plus
program and worksite-state consistency.

Validated 2026-12-26 on the pinned releases: of **865** candidate rows
(446 distinct references, 541 LCA cases), **752 rows validate** (379
references, 465 LCA cases). Exclusions: 103 rows cite a PERM-program
determination from an LCA (program mismatch, reported, never asserted as a
link); 10 rows were filed after the determination's validity expired (or
had no recorded expiry). All 865 passed issuance-precedes-filing and
one-determination-per-reference. Validated links have 0–356 days between
determination issuance and LCA filing (median 60). This is a small,
labeled subset — about 0.09% of FY2026 Q4 LCA worksite rows — and is never
extrapolated.

**Privacy rule (binding, tested).** DOL's PW disclosure file carries direct
employer point-of-contact (name, address, phone, email), employer phone,
tax-identifier (FEIN) and agent/attorney contact columns. They are not
necessary for any atlas analysis and never appear in recipes, examples,
linkage outputs, evidence files or logs; `tests/test_privacy_rule.py`
fails the suite if any scanned file references one. See the dol-pwd
builder repo's `PRIVACY-COLUMNS.md` for the necessity/scope assessment and
the recommendation to the registry orchestrator.

## Layout

* `manifest.json` — pinned dependency manifest (attach URLs, revisions,
  sha256, duckdb/package versions).
* `recipes/00_attach.sql` … `30_employer_views.sql` — the model.
* `examples/analysis1_offers_vs_schedule.*` — offers vs stated and schedule
  wages by SOC/worksite (SQL + Python + R entry points).
* `examples/analysis2_employer_trends.*` — employer sponsorship trends with
  filing and decision years kept separate.
* `examples/analysis3_market_coverage.*` — local labor-market comparison
  with explicit matched coverage (inclusion, unmatched, value-weighted
  coverage, real unmatched cases); the OEWS benchmark column is carried as
  blocked.
* `examples/transition_measurement_grouped.sql` +
  `examples/repin_status_measurement.py` — the audit-verified grouped
  v0.1.0→v0.2.0 status measurement (both rules on the same inputs).
* `evidence/transition-matrix-replays.json` — the verified 79-cell result,
  identical on both dol-visas pins.
* `tests/test_comparison_logic.py` — fixture tests for the boundary cases:
  annual/hourly/weekly/biweekly/monthly units, missing high bound, zero,
  reversed range, July boundary, out-of-scope dates, multi-site, town-split,
  High Wage, survey-source PW, dual denominators (release rows vs latest).
* `tests/test_privacy_rule.py` — the binding contact/tax-field exclusion.

## Blocked sources (exact records)

* **BLS OEWS** (`bls-oews` not built): 2026-12-22T23:35Z, plain `curl -sSL`,
  HTTP 403 with a 1,325-byte anti-bot page on all of
  `https://www.bls.gov/oes/tables.htm`,
  `https://www.bls.gov/oes/special-requests/oesm25ma.zip`,
  `https://download.bls.gov/pub/time.series/oe/oe.txt`,
  `https://www.bls.gov/oes/2025/may/oesm25ma.zip`.
  Re-tried 2026-12-26T17:28Z: `tables.htm` still 403 (1,323-byte anti-bot
  page); stopped on 403, nothing QCEW-related touched.
* **USCIS H-1B Employer Data Hub** (`uscis-h1b-employers` not built):
  2026-12-22T23:36Z, HTTP 403 (Akamai Access Denied) on
  `https://www.uscis.gov/tools/reports-and-studies/h-1b-employer-data-hub`,
  `https://www.uscis.gov/archive/h-1b-employer-data-hub-files`, and
  `https://www.uscis.gov/sites/default/files/document/data/h1b_datahubexport-2023.csv`.
  Re-tried 2026-12-26T17:28Z: the hub page itself now returns HTTP 403
  (Akamai Access Denied, 445 bytes, ref `18.a192117.1798306093.577d3d4a`);
  stopped on 403, no further URLs attempted. Client identification was
  never altered.

## Update rhythm (documentation, not schedulers)

* OFLC disclosure files: quarterly; check the performance page and rebuild
  `dol-visas` (which also clears the `pw_oes_year` defect).
* OFLC wage library: new vintage every July 1 (watch for mid-year revisions
  like 2025-08-01); rebuild `oflc-wages`.
* OEWS: annual May release — retest the endpoints above before assuming the
  block persists. USCIS Hub: quarterly — same retest rule.
