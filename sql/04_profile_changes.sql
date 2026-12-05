-- Analytical Data | BigQuery Standard SQL | dataset P1
-- Run in the BigQuery console (project selected) or: bq query --use_legacy_sql=false < this_file.sql
-- Window: the Date table starts on 2025-04-01 and every query filters on date >= '2025-04-01'.
-- Q3 2026 is in progress (Date.is_loaded = 1 through 2026-09-17), so it is flagged partial downstream.
-- Output saved as: data/processed/profile_changes.csv

-- 4. Profile changes: members with a second profile version, dated by the start of that version
WITH v1 AS (SELECT * FROM `P1.Member` WHERE version_number = 1),
v2 AS (SELECT * FROM `P1.Member` WHERE version_number = 2)
SELECT d.quarter_label,
  COUNT(*) AS profile_changes,
  COUNTIF(a.level_key != b.level_key) AS level_changes,
  COUNTIF(b.level_key - a.level_key = 1) AS level_step_up_one,
  COUNTIF(a.is_legacy_member = 1) AS legacy_members,
  COUNTIF(a.country_key != b.country_key) AS country_changes,
  COUNTIF(a.country_key = b.country_key AND a.department_key = b.department_key AND a.level_key = b.level_key AND a.segment_key = b.segment_key) AS no_tracked_change
FROM v1 a JOIN v2 b ON a.member_id = b.member_id
JOIN `P1.Date` d ON d.date_key = b.effective_from_date_key
GROUP BY d.quarter_label ORDER BY MIN(d.date);
