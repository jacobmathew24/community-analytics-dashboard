# Data quality log

Everything found while profiling dataset `P1` (`sql/00_data_profiling.sql`), what it affects and what was decided.
"Block" refers to the numbered query blocks in that file.

| # | Finding | Evidence | Effect on the analysis | Decision |
|---|---|---|---|---|
| 1 | Member has more rows than members: 9,573 rows, 9,100 distinct `member_id`, 473 second versions | block 4 | Counting rows would overstate members by 5.2% | Count distinct `member_id`; use `is_current = 1` for the current profile |
| 2 | 2,700 legacy members, all with a version 1 starting 2025-04-01 | block 6 | They did not "join" on the first day of the window | Treated as already present; excluded from new-member counts, included in members at quarter end |
| 3 | No exit date for members. `effective_to_date_key` is 99991231 on all 9,100 current rows and the day before version 2 starts on the 473 older rows, so it ends a version, not membership | block 4, column check | Members at quarter end can only rise | Stated on the dashboard; no churn or retention metric is shown |
| 4 | Q3 2026 is partly loaded: 79 of 92 days (through 2026-09-17) | block 3 | A like-for-like comparison with a closed quarter would be wrong | Shown faded and labelled partial; never compared; headline uses Q2 2026 |
| 5 | Flagship events have capacity 0; their 15 sessions carry the seats | blocks 8, 9 | Summing capacity over top-level events only would drop 4,388 seats; counting every row as an event would count a flagship and each of its sessions separately | Events counted at top level; seats summed over all rows |
| 6 | 52 events (all virtual, and only virtual) have no host country | blocks 8, 9; `verify.py` | A country chart cannot place them | Country views use the 73 events that have a host country, and say so |
| 7 | One event is flagged upcoming at extract (EV-0141, Rome meetup, 2026-09-22) | block 8; `sql/06` | It has not happened | Excluded from every count; noted on the Italy row |
| 8 | Level (1 to 7), segment (1 to 5) and topic keys have no lookup table | schema | Their meaning is unknown | Levels shown as raw keys; segment and topic not used |
| 9 | Channel (7 rows) and Contribution type (8 rows) are referenced by no table | block 2 | No fact exists to count against them | Left out; kept in `data/raw` |
| 10 | Only `Event.organizer_program_key` points at Program (1 = SAP Champions, 2 = SAP Mentors, NULL for Community team) | block 2 | `organizer_type` carries the same split plus Community team | Dashboard reads `organizer_type` |
| 11 | No orphan keys: Member to Department, Country and Date all 0; Event to Country, Program and parent Event all 0 | block 5; `verify.py` | None | No rows dropped by any join |
| 12 | Of 473 version changes, 446 change the level (all by exactly +1), 19 change only department and/or segment, 8 repeat every tracked field | block 7 | A "profile change" is not always a level change | Dashboard shows level changes (446), country changes (0) and the 8 with no tracked change as separate figures; the 19 department or segment only changes are the remainder of the 473 |
| 13 | No event starts before 2025-04-01 and the Date table starts that day | `verify.py` | The window start removes nothing | Window start kept, as the brief required |
| 14 | The dataset reports location US, while the brief said EU | dataset metadata | A job run in the wrong location fails | Export script defaults to `--location US` |
| 15 | There is no attendance, registration, target or plan in any table | schema | Attendance rate, fill rate and "against target" cannot be computed | None shown; no target line drawn |

## Limits of this repository's snapshot

- All eight tables are in `data/raw`. Each was compared with the BigQuery table when added: row counts, and for Member (9,573 rows) and Date (548 rows) an MD5 of every value in every column, in key order. Both matched exactly.
- `data/processed` comes from the SQL run in BigQuery; `scripts/verify.py` rebuilds all seven tables from `data/raw` with pandas and requires an exact match (50 checks, none skipped at the time of writing).
- Everything is a snapshot taken once. Nothing here reads BigQuery live.
