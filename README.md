# sponsorship-atlas

U.S. Employer Sponsorship & Wage Atlas: a **tested package of cross-catalog
SQL/Python/R recipes** over the pinned datapond releases
[`dol-visas`](https://huggingface.co/datasets/Nason/dol-visas-database) and
[`oflc-wages`](https://huggingface.co/datasets/Nason/oflc-wages-database).
Chosen over a derived data release on size grounds: the DOL database is
3.7 GB and is **not copied again**; the recipes attach the pinned revisions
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
original values. Since **v0.2.0** (pinned to the repaired dol-visas revision
`c2c05813…`, which populates `pw_oes_year`), `exact` is reachable: the
schedule row is identified by the filing's own stated OES wage year. "Exact"
refers to the wage YEAR only — the ALC family, primary worksite, SOC, level
and their applicability are still taken from the filing or assumed (audit
caution, binding). Filings without a clean stated July–June year keep the
named modeled scenario *"wage year in effect on received_date"* with July-1
boundary and adjacent-year sensitivity (recipe 20 shows the pattern). The
v0.1.0 recipe is archived at `recipes/archive/10_wage_comparison_v0.1.0.sql`
as the reproducible historical result against revision `0937b080…`;
`examples/repin_status_measurement.py` measures the v1→v2 status changes.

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
2026-12-22T23:36Z), so an audited alias bridge cannot be built or tested,
and FEIN-based within-DOL joins must not ship as reversible keys. Recipe 30
ships the independent employer-year views for LCA and PERM instead, plus
filing-year-vs-decision-year marginals. No petition-to-LCA conversion rates,
no applicant-level inference.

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
* `tests/test_comparison_logic.py` — fixture tests for the boundary cases:
  annual/hourly/weekly/biweekly/monthly units, missing high bound, zero,
  reversed range, July boundary, out-of-scope dates, multi-site, town-split,
  High Wage, survey-source PW.

## Blocked sources (exact records)

* **BLS OEWS** (`bls-oews` not built): 2026-12-22T23:35Z, plain `curl -sSL`,
  HTTP 403 with a 1,325-byte anti-bot page on all of
  `https://www.bls.gov/oes/tables.htm`,
  `https://www.bls.gov/oes/special-requests/oesm25ma.zip`,
  `https://download.bls.gov/pub/time.series/oe/oe.txt`,
  `https://www.bls.gov/oes/2025/may/oesm25ma.zip`.
* **USCIS H-1B Employer Data Hub** (`uscis-h1b-employers` not built):
  2026-12-22T23:36Z, HTTP 403 (Akamai Access Denied) on
  `https://www.uscis.gov/tools/reports-and-studies/h-1b-employer-data-hub`,
  `https://www.uscis.gov/archive/h-1b-employer-data-hub-files`, and
  `https://www.uscis.gov/sites/default/files/document/data/h1b_datahubexport-2023.csv`.
  Client identification was never altered.

## Update rhythm (documentation, not schedulers)

* OFLC disclosure files: quarterly; check the performance page and rebuild
  `dol-visas` (which also clears the `pw_oes_year` defect).
* OFLC wage library: new vintage every July 1 (watch for mid-year revisions
  like 2025-08-01); rebuild `oflc-wages`.
* OEWS: annual May release — retest the endpoints above before assuming the
  block persists. USCIS Hub: quarterly — same retest rule.
