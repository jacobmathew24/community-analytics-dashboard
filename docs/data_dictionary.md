# Data dictionary

BigQuery dataset `P1` (reported location: US). Eight tables, loaded through 17 Sep 2026. Column names and types come from
`INFORMATION_SCHEMA.COLUMNS`; the descriptions below are read from the column names and the values seen while profiling
(`sql/00_data_profiling.sql`). Where the data does not say what a key means, this file says so rather than guessing.

Exports are in `data/raw/<table>.csv` (table name in lower snake case). An empty cell is a NULL.

## How the tables connect

```
Country ─┬─< Member >── Department            Member: one row per member *version* (slowly changing dimension)
         │      └── Date (effective_from_date_key)
         └─< Event >── Program (organizer_program_key)
                └── Date (event_start_date_key)      Event.parent_event_key points back at Event
Channel, Contribution type: no other table references them
```

Foreign keys were confirmed with an `INFORMATION_SCHEMA` search for the key names and with orphan checks
(Member to Department, Country and Date: 0 orphans; Event to Country, Program and parent Event: 0 orphans, checked by
`scripts/verify.py`). The tables do not declare constraints, so these links are inferred from key names and verified.

## Tables

| Table | Rows | In the dashboard? | Role |
|---|---:|---|---|
| Member | 9,573 | yes | one row per version of a member's profile |
| Event | 141 | yes | one row per event or flagship session |
| Country | 28 | yes | lookup: country name and code |
| Department | 12 | yes | lookup: department and department group |
| Date | 548 | yes | calendar 2025-04-01 to 2026-09-30, with a loaded flag |
| Program | 2 | yes, indirectly | lookup referenced by `Event.organizer_program_key`; the dashboard reads `Event.organizer_type` instead |
| Channel | 7 | no | lookup, referenced by no table: nothing to count |
| Contribution type | 8 | no | lookup, referenced by no table: nothing to count |

### Member (9,573 rows, 9,100 distinct `member_id`)

| Column | Type | Meaning |
|---|---|---|
| member_key | INT64 | surrogate key of the version row |
| member_id | STRING | the member (`M000001` style); repeats across versions |
| member_handle | STRING | pseudonymous handle (`u_` plus 8 hex characters). No name or contact detail exists in the table |
| version_number | INT64 | 1 or 2. 9,100 first versions, 473 second versions |
| is_current | INT64 | 1 on the latest version of each member (9,100 rows) |
| effective_from_date_key | INT64 | start of the version, `YYYYMMDD`. Joins to `Date.date_key` |
| effective_to_date_key | INT64 | end of the version: the day before version 2 starts, or `99991231` (open-ended) on current rows. Not used |
| segment_key | INT64 | values 1 to 5. **No lookup table**, so the dashboard never names a segment |
| country_key | INT64 | joins to `Country.country_key` |
| department_key | INT64 | joins to `Department.department_key` |
| level_key | INT64 | values 1 to 7. **No lookup table**, so levels appear as raw keys |
| is_legacy_member | INT64 | 1 for the 2,700 members already present on 2025-04-01 (all of them start that day) |

### Event (141 rows)

| Column | Type | Meaning |
|---|---|---|
| event_key / event_id | INT64 / STRING | surrogate key and readable id (`EV-0001`) |
| event_name | STRING | title |
| event_type | STRING | Meetup, Webinar, Flagship Session, Ask the Experts, Workshop, Flagship Event |
| event_format | STRING | In-person (80), Virtual (52), Hybrid (9) |
| host_country_key | INT64 | joins to `Country`. NULL on all 52 virtual events and only on those |
| host_city | STRING | city, or `Online` |
| event_start_date_key / event_end_date_key | INT64 | `YYYYMMDD`. Start joins to `Date` |
| duration_minutes | INT64 | length |
| capacity | INT64 | seats offered, 0 to 1,170. The 3 flagship events carry 0; their 15 sessions carry the seats |
| topic_key | INT64 | 30 distinct values, 3 NULL. **No lookup table**; not used |
| parent_event_key | INT64 | set only on the 15 flagship sessions, pointing at their flagship event |
| organizer_type | STRING | Community team (69), Champions-led (51), Mentors-led (21) |
| organizer_program_key | INT64 | 1 = SAP Champions, 2 = SAP Mentors, NULL for Community team |
| is_flagship_session | INT64 | 1 on the 15 sessions |
| is_upcoming_at_extract | INT64 | 1 on one event (EV-0141, a Rome meetup on 2026-09-22) |

### Date (548 rows, 23 columns)

`date_key` (INT64 `YYYYMMDD`), `date`, `year`, `quarter_num`, `quarter_label` (`Q2 2025` style, calendar quarters),
`quarter_start_date`, `month_num`, `month_name`, `year_month`, `month_start_date`, `iso_year`, `iso_week_num`,
`week_start_date`, `day_of_week_num`, `day_name`, `is_weekend`, `day_of_quarter`, `days_in_month`, `days_in_quarter`,
`is_loaded`, `month_status`, `quarter_status` (`Closed` or `In progress`), `is_current_quarter`.

`is_loaded = 1` for every day up to 2026-09-17. That is why Q3 2026 has 79 of 92 days loaded.
The dashboard uses `date_key`, `date`, `quarter_label` and `is_loaded`.

### Country (28 rows)

`country_key`, `country_code` (ISO 2-letter), `country_name`, `sub_region`, `is_eu_member`, `primary_language`, `region`
(all EMEA). The dashboard uses the key, code and name.

### Department (12 rows)

`department_key`, `department_name`, `department_group` (Technology, Services, Business, Academia). The dashboard filters by group.

### Program (2 rows)

`program_key`, `program_name` (SAP Champions, SAP Mentors), `program_type`.

### Channel (7 rows) and Contribution type (8 rows)

`channel_key`, `channel_name`, `channel_group`; `contribution_type_key`, `contribution_type_name`, `contribution_category`,
`base_points`. No table holds a `channel_key` or `contribution_type_key`, so there is no fact to count against them.
They are included in `data/raw` for completeness and are not used.

## Processed tables (`data/processed`)

Each file is the result of one SQL file and can also be rebuilt with `scripts/build_processed.py`.

| File | From | One row per | Columns |
|---|---|---|---|
| quarter_series.csv | sql/01 | quarter | quarter_label, loaded_days, days, joined, members_end, events, seats, seats_inperson, seats_virtual, seats_hybrid, host_countries |
| country_reach.csv | sql/02 | country with members | country_name, country_code, members, events, member_share_pct, event_share_pct, gap_pp |
| event_types.csv | sql/03 | event type (flagship events excluded) | name, events, seats, avg_seats |
| organizers.csv | sql/03 | organiser type | name, events |
| profile_changes.csv | sql/04 | quarter of the second version | profile_changes, level_changes, level_step_up_one, legacy_members, country_changes, no_tracked_change |
| member_cube.csv | sql/05 | country x department group x level | legacy, q2_2025 … q3_2026 (members by the quarter they joined) |
| upcoming_events.csv | sql/06 | upcoming event | event_id, event_type, host_city, country_name, start_date |
