-- Analytical Data | BigQuery Standard SQL | dataset P1
-- Run in the BigQuery console (project selected) or: bq query --use_legacy_sql=false < this_file.sql
-- Window: the Date table starts on 2025-04-01 and every query filters on date >= '2025-04-01'.
-- Q3 2026 is in progress (Date.is_loaded = 1 through 2026-09-17), so it is flagged partial downstream.
-- Output saved as: data/processed/member_cube.csv

-- 5. Member cube behind the filters: current country, department group and level key, split by the quarter the member joined
--    cohort 0 = legacy (present on 2025-04-01), 1 = Q2 2025 ... 6 = Q3 2026. One row per country, group, level.
WITH v1 AS (SELECT member_id, effective_from_date_key AS k, is_legacy_member AS lg FROM `P1.Member` WHERE version_number = 1),
cur AS (SELECT member_id, country_key, department_key, level_key FROM `P1.Member` WHERE is_current = 1),
j AS (
  SELECT cur.country_key, cur.department_key, cur.level_key,
    IF(v1.lg = 1, 0, CASE d.quarter_label WHEN 'Q2 2025' THEN 1 WHEN 'Q3 2025' THEN 2 WHEN 'Q4 2025' THEN 3 WHEN 'Q1 2026' THEN 4 WHEN 'Q2 2026' THEN 5 WHEN 'Q3 2026' THEN 6 END) AS cohort
  FROM cur JOIN v1 USING (member_id) JOIN `P1.Date` d ON d.date_key = v1.k)
SELECT c.country_code, dep.department_group, j.level_key,
  COUNTIF(cohort = 0) AS legacy, COUNTIF(cohort = 1) AS q2_2025, COUNTIF(cohort = 2) AS q3_2025, COUNTIF(cohort = 3) AS q4_2025,
  COUNTIF(cohort = 4) AS q1_2026, COUNTIF(cohort = 5) AS q2_2026, COUNTIF(cohort = 6) AS q3_2026
FROM j JOIN `P1.Country` c USING (country_key)
JOIN `P1.Department` dep USING (department_key)
GROUP BY 1, 2, 3 ORDER BY 1, 2, 3;
