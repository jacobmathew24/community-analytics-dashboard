# Methodology: procedures and metric definitions

## Procedure, step by step

| # | Step | What was done | Where |
|---|---|---|---|
| 1 | Read the schema | Listed the eight tables and every column with `INFORMATION_SCHEMA`, then looked for keys that connect them | `sql/00_data_profiling.sql` (blocks 1, 2) |
| 2 | Profile the data | Row counts, calendar coverage, version structure of Member, orphan keys, legacy members, what changes between versions, event structure | `sql/00_data_profiling.sql` (blocks 3 to 10), findings in [data_quality_log.md](data_quality_log.md) |
| 3 | Check the brief against the schema | Wrote down which requested metrics the tables can support and which they cannot | [scope_decisions.md](scope_decisions.md) |
| 4 | Fix the window and the quarters | Window starts 2025-04-01 (the Date table's first day). Calendar quarters; Q3 2026 flagged as in progress | below |
| 5 | Define each metric once | One definition per metric, written before any chart (below) | below |
| 6 | Write the queries | Six BigQuery Standard SQL files, one output file each | `sql/01` to `sql/06` |
| 7 | Export | Raw tables to `data/raw`, query results to `data/processed` | `scripts/export_from_bigquery.py`, `data/` |
| 8 | Rebuild independently | The same tables recomputed with pandas, so SQL and Python can be compared | `scripts/build_processed.py` |
| 9 | Generate the dashboard data | `data/processed/*.csv` become `dashboard/data.js`; the page contains no typed-in numbers | `scripts/build_dashboard_data.py` |
| 10 | Build the dashboard | Single HTML page, hand-written SVG charts, no chart library | `dashboard/index.html` |
| 11 | Verify | Consistency checks, independent recomputation, byte comparison of generated files, unit tests | `scripts/verify.py`, `tests/` |
| 12 | Look at it | Rendered at desktop and phone width in a headless browser; checked for overflow and console errors; screenshots saved | `docs/img/` |

## Window and quarters

- Nothing before **1 April 2025** is included. This is also the first day of the Date table, so no event or member version falls outside it (checked).
- Quarters are calendar quarters, labelled from `Date.quarter_label`: Q2 2025, Q3 2025, Q4 2025, Q1 2026, Q2 2026, Q3 2026.
- Data is loaded through **17 Sep 2026** (`Date.is_loaded`). Q3 2026 has **79 of 92 days**, so it is drawn faded, labelled "partial" and
  **never compared with a closed quarter**. Headline figures use **Q2 2026**, the latest closed quarter.
- Comparisons shown: change against the previous quarter, and against the same quarter a year earlier (Q2 2026 vs Q2 2025).
  Percent change is `(current - earlier) / earlier`.

## Metric definitions

### Members (`sql/01`, `sql/05`)

- A **member** is a distinct `member_id`. Member is a slowly changing dimension: one row per version, `is_current = 1` marks the latest.
  9,573 rows describe 9,100 members.
- **Joined quarter** is the quarter of `effective_from_date_key` on version 1.
- **Legacy members** (`is_legacy_member = 1`, 2,700) all have a version 1 starting on 2025-04-01. They are treated as **already present**, not as joiners on that day. Otherwise Q2 2025 would show 3,424 joiners instead of 724.
- **New members** in a quarter = non-legacy members whose version 1 starts in it.
- **Members at quarter end** = legacy members + all joiners up to and including that quarter. The data has no exit date, so this count can only rise. (`effective_to_date_key` ends a *version*, not membership.)
- **Filters** (country, department group, level) use each member's **current** profile (`is_current = 1`), split by the quarter they joined, from the member cube.

### Events and seats (`sql/01`, `sql/03`)

- **Events held** = events with no parent (`parent_event_key IS NULL`), starting in the window, excluding `is_upcoming_at_extract = 1`. A flagship event counts **once**; its 15 sessions are children and are not counted again.
- **Seats offered** = `SUM(capacity)` over **all** rows of held events. Flagship events have capacity 0 and their sessions carry the seats, so nothing is double counted.
  Capacity is seats offered. The data has no registrations or attendance, so no attendance rate exists.
- **Event seats per 100 members** (headline KPI) = `seats offered in the quarter / members at that quarter's end × 100`.
  It asks whether event capacity keeps pace with the membership.
- **Countries hosting an event** = distinct `host_country_key` among held top-level events in the quarter. Virtual events have no host country.
- **Event type table** counts every row except `Flagship Event` (5 types: Webinar, Ask the Experts, Flagship Session, Meetup, Workshop). Average seats = seats / events, one decimal.
- **Organiser** = `organizer_type` on top-level held events.

### Reach by country (`sql/02`)

- **Member share** = country's current members / all current members. **Event share** = country's held top-level events with a host country / all such events (73).
- **Gap (pp)** = member share - event share, in percentage points. Positive means more members than events; negative means more events than members.
- Percentages are rounded to two decimals, as BigQuery `ROUND` does (half away from zero).

### Profile changes (`sql/04`)

- A **profile change** is a member with a version 2. It is dated by the quarter in which version 2 starts. 473 members.
- A **level change** is `level_key` differing between version 1 and 2; a **level step up of one** is `level_key` rising by exactly 1.
- **No tracked change**: country, department, level and segment keys are all identical in both versions (8 members).
- Level names are not in the data, so levels appear as raw keys 1 to 7.

## Rules applied everywhere

1. Every figure is computable from the tables in this repository; none is estimated or typed in.
2. A metric the schema cannot support is left out, not approximated ([scope_decisions.md](scope_decisions.md)).
3. No placeholder categories. Where a key has no lookup table (level, segment, topic), it is shown as the raw key or not at all.
4. A partial quarter is shown as partial and not compared.

## How each number is checked

`python scripts/verify.py` (details in the README):

- **Row counts and structure** of the raw tables, e.g. 3 flagship events with capacity 0, 15 sessions each with a parent, virtual events and only virtual events with no host country.
- **Cross-file totals**: members at quarter end equals legacy plus cumulative joiners; the member cube adds to the same totals; seats by format add to seats; seats by event type equal seats by quarter; organisers add to top-level events.
- **Independent recomputation** from `data/raw/event.csv`: every event figure in the processed tables, including country shares with BigQuery-style rounding.
- **Member and date figures**: rebuilt from `data/raw/member.csv` and `date.csv`; every processed table must match the SQL output exactly.
- **Dashboard**: `dashboard/data.js` must equal what the processed tables generate, and the SQL shown on the page must equal `sql/01` to `sql/06`.
- **Unit tests** (`tests/`) run the pandas logic on a small invented fixture whose expected answers are worked out by hand.
