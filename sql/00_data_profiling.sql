-- Analytical Data | BigQuery Standard SQL | dataset P1
-- 00 Data profiling: checks run BEFORE any metric was defined. Nothing here feeds the dashboard directly;
-- the findings are written up in docs/data_quality_log.md.

-- 1. Row count of every table
SELECT 'Channel' AS tbl, COUNT(*) AS n FROM `P1.Channel`
UNION ALL SELECT 'Contribution type', COUNT(*) FROM `P1.Contribution type`
UNION ALL SELECT 'Country', COUNT(*) FROM `P1.Country`
UNION ALL SELECT 'Date', COUNT(*) FROM `P1.Date`
UNION ALL SELECT 'Department', COUNT(*) FROM `P1.Department`
UNION ALL SELECT 'Event', COUNT(*) FROM `P1.Event`
UNION ALL SELECT 'Member', COUNT(*) FROM `P1.Member`
UNION ALL SELECT 'Program', COUNT(*) FROM `P1.Program`
ORDER BY 1;

-- 2. Which tables carry a key that points at Channel, Contribution type or Program?
--    Expected answer: only Event.organizer_program_key (Program). Channel and Contribution type have no fact table.
SELECT table_name, column_name, data_type
FROM P1.INFORMATION_SCHEMA.COLUMNS
WHERE column_name IN ('channel_key', 'contribution_type_key', 'program_key', 'organizer_program_key')
ORDER BY table_name, column_name;

-- 3. Date coverage by quarter: first and last day, and how many days are loaded
SELECT quarter_label, MIN(date) AS first_day, MAX(date) AS last_day, COUNT(*) AS days,
  SUM(is_loaded) AS loaded_days, ANY_VALUE(quarter_status) AS qstatus, MAX(is_current_quarter) AS is_current
FROM `P1.Date` GROUP BY quarter_label ORDER BY first_day;

-- 4. Member is a slowly changing dimension: one row per version
SELECT version_number, is_current, is_legacy_member, COUNT(*) AS n
FROM `P1.Member` GROUP BY 1, 2, 3 ORDER BY 1, 2, 3;

SELECT 'rows' AS k, COUNT(*) AS n FROM `P1.Member`
UNION ALL SELECT 'distinct member_id', COUNT(DISTINCT member_id) FROM `P1.Member`
UNION ALL SELECT 'current rows', COUNTIF(is_current = 1) FROM `P1.Member`;

-- 5. Orphan keys: Member rows whose key does not exist in the lookup (all three should return 0)
SELECT 'department' AS lookup_table, COUNT(*) AS orphans FROM `P1.Member` m LEFT JOIN `P1.Department` x USING (department_key) WHERE x.department_key IS NULL
UNION ALL SELECT 'country', COUNT(*) FROM `P1.Member` m LEFT JOIN `P1.Country` x USING (country_key) WHERE x.country_key IS NULL
UNION ALL SELECT 'effective_from date', COUNT(*) FROM `P1.Member` m LEFT JOIN `P1.Date` d ON d.date_key = m.effective_from_date_key WHERE d.date_key IS NULL;

-- 6. Legacy members: when does their first version start?  (All on 2025-04-01, so they are "already present", not "joined that day".)
SELECT effective_from_date_key, COUNT(*) AS n
FROM `P1.Member` WHERE version_number = 1 AND is_legacy_member = 1 GROUP BY 1;

-- 7. What changes between version 1 and version 2 of a member?
WITH v1 AS (SELECT * FROM `P1.Member` WHERE version_number = 1),
v2 AS (SELECT * FROM `P1.Member` WHERE version_number = 2)
SELECT
  CONCAT(IF(a.country_key != b.country_key, 'country ', ''), IF(a.department_key != b.department_key, 'department ', ''),
         IF(a.level_key != b.level_key, 'level ', ''), IF(a.segment_key != b.segment_key, 'segment ', '')) AS changed_attributes,
  COUNT(*) AS n,
  COUNTIF(a.is_current = 1) AS v1_still_current,
  COUNTIF(b.is_current = 0) AS v2_not_current
FROM v1 a JOIN v2 b ON a.member_id = b.member_id
GROUP BY 1 ORDER BY 2 DESC;

-- 8. Event structure: type x format, with capacity and upcoming flags
SELECT event_format, event_type, COUNT(*) AS n, COUNTIF(host_country_key IS NULL) AS null_host,
  COUNTIF(parent_event_key IS NOT NULL) AS children, MIN(capacity) AS min_cap, MAX(capacity) AS max_cap,
  ROUND(AVG(capacity), 1) AS avg_cap, COUNTIF(is_upcoming_at_extract = 1) AS upcoming
FROM `P1.Event` GROUP BY 1, 2 ORDER BY 1, 2;

-- 9. Event organisers, flagship sessions, missing host country and missing capacity
SELECT 'event_organizer' AS k, CONCAT(organizer_type, ' / program_key=', IFNULL(CAST(organizer_program_key AS STRING), 'null')) AS name, COUNT(*) AS n
FROM `P1.Event` GROUP BY 1, 2
UNION ALL SELECT 'event_flagship_session', CAST(is_flagship_session AS STRING), COUNT(*) FROM `P1.Event` GROUP BY 1, 2
UNION ALL SELECT 'event_without_host_country', 'rows', COUNTIF(host_country_key IS NULL) FROM `P1.Event`
UNION ALL SELECT 'event_null_capacity', 'rows', COUNTIF(capacity IS NULL) FROM `P1.Event`
ORDER BY 1, 3 DESC;

-- 10. Members by department group (current profile)
SELECT d.department_group, COUNT(*) AS members
FROM `P1.Member` m JOIN `P1.Department` d USING (department_key)
WHERE m.is_current = 1 GROUP BY 1 ORDER BY 2 DESC;
