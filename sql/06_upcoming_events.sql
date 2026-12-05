-- Analytical Data | BigQuery Standard SQL | dataset P1
-- Run in the BigQuery console (project selected) or: bq query --use_legacy_sql=false < this_file.sql
-- Window: the Date table starts on 2025-04-01 and every query filters on date >= '2025-04-01'.
-- Q3 2026 is in progress (Date.is_loaded = 1 through 2026-09-17), so it is flagged partial downstream.
-- Output saved as: data/processed/upcoming_events.csv

-- 6. Events flagged as upcoming at extract time. They are excluded from every event metric and named in a dashboard note.
SELECT e.event_id, e.event_type, e.host_city, c.country_name,
  PARSE_DATE('%Y%m%d', CAST(e.event_start_date_key AS STRING)) AS start_date
FROM `P1.Event` e
LEFT JOIN `P1.Country` c ON c.country_key = e.host_country_key
WHERE e.is_upcoming_at_extract = 1
ORDER BY e.event_start_date_key;
