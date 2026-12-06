# Analytical Data: a community-programme analytics dashboard

An end-to-end analytics project: profile a BigQuery dataset, decide what it can and cannot answer, write the SQL,
export the data, rebuild the numbers independently in Python, and ship a dashboard whose every figure traces back to a query.

![Dashboard, desktop](docs/img/dashboard-desktop.jpg)

**Open the dashboard:** `dashboard/index.html` (double-click it, or use GitHub Pages: Settings → Pages → deploy from the `main` branch, root folder).
It is one HTML file plus `data.js`. No build step and no server needed.

## Screenshots

Full page at 1440 px, and the phone layout at 390 px.

<p>
  <img src="docs/img/dashboard-full.jpg" alt="Full dashboard, desktop" width="62%">
  <img src="docs/img/dashboard-phone-top.jpg" alt="Dashboard summary on a phone" width="17%">
  <img src="docs/img/dashboard-phone-growth.jpg" alt="Member growth on a phone" width="17%">
</p>

## The question

The dataset describes a community programme: members, events, countries and departments, April 2025 to September 2026.
The dashboard asks **are events keeping pace with the growth of the membership, and where?**

## What the data says

Figures are for **Q2 2026**, the latest closed quarter (Q3 2026 has 79 of 92 days loaded, so it is shown as partial and never compared).

- **The membership grew faster than event capacity.** Members rose from 3,424 at the end of Q2 2025 to 7,853 a year later (+129%), while seats offered per quarter went from 7,450 to 9,343 (+25%). Event seats per 100 members fell from **218 to 119 (−45%)**.
- **New members per quarter doubled**: 724 in Q2 2025, 1,476 in Q2 2026 (+104%).
- **Webinars carry the capacity.** 38 webinars offered 23,639 of the 39,974 seats held in the window (59%), averaging 622 seats each against 98 for the 61 meetups.
- **Reach does not follow membership.** Italy has 4.75% of members and no events held; France, the United Kingdom and Switzerland also have a bigger share of members than of events. Spain (13.7% of events, 5.4% of members) and Saudi Arabia (9.6% of events, 2.5% of members) have the largest surplus of events. Five countries hosted no event: Italy, Ireland, Czechia, Norway and Kenya (1,018 members between them).
- **Profile changes are almost always a level step.** 473 members (5.2%) have a second profile version; 446 of those moved up exactly one level, 19 changed only department or segment, 8 repeated every tracked field, and none changed country.

Every number above is on the dashboard and reproduced by the files in this repository.

## What was left out, and why

The original brief asked for recruiting metrics (applications, offers, time to hire, headcount against plan, source effectiveness,
onboarding against a 95% target). This dataset has no tables for any of them, and the brief said *"If a metric cannot be
computed from the schema, leave it out"*. They are left out, and the reasons are written down in [docs/scope_decisions.md](docs/scope_decisions.md).
Also not shown: churn (no exit date), attendance (only capacity exists), and names for levels, segments or topics (no lookup tables).

## Procedure

| Step | What | Where |
|---|---|---|
| 1 | Profile the schema and the data: row counts, keys, orphans, slowly changing dimension, calendar coverage | [`sql/00_data_profiling.sql`](sql/00_data_profiling.sql) |
| 2 | Log every data-quality finding and the decision it led to | [docs/data_quality_log.md](docs/data_quality_log.md) |
| 3 | Check each requested metric against the schema; keep what is computable | [docs/scope_decisions.md](docs/scope_decisions.md) |
| 4 | Define each metric once, with the window and the partial-quarter rule | [docs/methodology.md](docs/methodology.md) |
| 5 | Write six queries, one per output table | [`sql/01`–`06`](sql/) |
| 6 | Export raw tables and query results | [`data/raw`](data/raw), [`data/processed`](data/processed) |
| 7 | Recompute the same tables with pandas | [`scripts/build_processed.py`](scripts/build_processed.py) |
| 8 | Turn the processed tables into the dashboard's only data file | [`scripts/build_dashboard_data.py`](scripts/build_dashboard_data.py) |
| 9 | Build the dashboard (hand-written SVG charts, filters, tooltips, table view for every chart) | [`dashboard/index.html`](dashboard/index.html) |
| 10 | Verify: totals agree across files, event figures recomputed from raw, generated files match, unit tests | [`scripts/verify.py`](scripts/verify.py), [`tests/`](tests/) |
| 11 | Render at desktop and phone width, check overflow and console errors, save screenshots | [`docs/img`](docs/img) |

```
raw tables (BigQuery P1)
  └─ sql/01–06 ─────────────► data/processed/*.csv ──► scripts/build_dashboard_data.py ──► dashboard/data.js ──► dashboard/index.html
  └─ data/raw/*.csv ─ scripts/build_processed.py ─► (same tables, rebuilt in pandas)  ◄── scripts/verify.py compares the two routes
```

## Reproduce it

Requires Python 3.9+.

```bash
pip install -r requirements.txt

# 1. Check every number: raw tables -> processed tables -> dashboard (50 checks)
python scripts/verify.py
python -m unittest discover -s tests -v

# 2. Rebuild everything from the raw tables, then open dashboard/index.html
python scripts/build_processed.py          # data/raw -> data/processed (pandas)
python scripts/build_dashboard_data.py     # data/processed -> dashboard/data.js
```

`verify.py` rebuilds all seven processed tables from the raw CSVs and requires them to match the files produced by the SQL
in BigQuery. If a required raw file is missing it reports **SKIP**, which means *not verified*, not *passed*.

### Refreshing the raw data from BigQuery

All eight raw tables are already in `data/raw`. To pull a fresh export from your own BigQuery project instead:

```bash
gcloud auth login
python scripts/export_from_bigquery.py --project YOUR_PROJECT_ID     # dataset P1, location US by default
python scripts/build_processed.py
python scripts/build_dashboard_data.py
python scripts/verify.py
```

To re-run the SQL itself, paste any file from `sql/` into the BigQuery console with the project selected; each file's header
names the CSV it produces.

## Repository layout

```
dashboard/        index.html (the page) and data.js (generated)
data/raw/         one CSV per BigQuery table
data/processed/   query results behind every chart
sql/              00 profiling, 01–06 the queries behind the dashboard
scripts/          export, rebuild, generate dashboard data, verify
tests/            unit tests (export script offline, pandas logic on an invented fixture)
docs/             methodology, data dictionary, data-quality log, scope decisions, screenshots
```

## Key definitions

Full detail in [docs/methodology.md](docs/methodology.md).

- **Members at quarter end** = 2,700 legacy members (already present on 2025-04-01) + everyone who joined up to that quarter. There is no exit date, so the count only rises.
- **Events held** = top-level events (a flagship event counts once), excluding the one upcoming event.
- **Seats offered** = sum of `capacity` over all held rows (flagship sessions carry the seats).
- **Event seats per 100 members** = seats offered in the quarter ÷ members at quarter end × 100.

## Limits

- **Snapshot**: data is loaded through 17 Sep 2026; Q3 2026 is partial.
- **Two routes, one answer**: `data/processed` comes from the SQL run in BigQuery. The pandas rebuild from `data/raw` reproduces every table exactly, and `tests/` also checks the pandas logic on a small invented fixture.
- **No lookups for level, segment or topic**, so levels appear as raw keys.
- **Capacity is not attendance**: nothing in the data records who attended.
- **Pseudonymous data**: `member_handle` is a hashed-looking handle and no names or contact details exist in the data, and `data/raw/member.csv` is published as exported. Check you are allowed to publish it before keeping the repository public.
- **Fonts**: the page asks Google Fonts for Inter and falls back to system fonts offline.

## Licence

The code and documentation are released under the [MIT licence](LICENSE), copyright 2026 Jacob Mathew.
The data in `data/` comes from the BigQuery dataset P1 and is included only so the analysis can be reproduced. It is not covered by the MIT licence.

## Tools

BigQuery Standard SQL · Python (pandas, numpy, requests) · plain HTML, CSS and JavaScript with hand-written SVG charts.
