-- Analytical Data | BigQuery Standard SQL | dataset P1
-- Run in the BigQuery console (project selected) or: bq query --use_legacy_sql=false < this_file.sql
-- Window: the Date table starts on 2025-04-01 and every query filters on date >= '2025-04-01'.
-- Q3 2026 is in progress (Date.is_loaded = 1 through 2026-09-17), so it is flagged partial downstream.
-- Output saved as: data/processed/quarter_series.csv

-- 1. Quarter series: new members, members at quarter end, events held, seats offered, host countries
WITH q AS (
  SELECT quarter_label, MIN(date) AS qstart, SUM(is_loaded) AS loaded_days, COUNT(*) AS days
  FROM `P1.Date` WHERE date >= '2025-04-01' GROUP BY quarter_label),
joined AS (
  SELECT d.quarter_label, COUNT(*) AS n_joined
  FROM `P1.Member` m
  JOIN `P1.Date` d ON d.date_key = m.effective_from_date_key
  WHERE m.version_number = 1 AND m.is_legacy_member = 0 GROUP BY 1),
legacy AS (SELECT COUNT(*) AS n FROM `P1.Member` WHERE version_number = 1 AND is_legacy_member = 1),
ev AS (
  SELECT d.quarter_label,
    COUNTIF(e.parent_event_key IS NULL) AS events,
    SUM(e.capacity) AS seats,
    SUM(IF(e.event_format = 'In-person', e.capacity, 0)) AS seats_inperson,
    SUM(IF(e.event_format = 'Virtual', e.capacity, 0)) AS seats_virtual,
    SUM(IF(e.event_format = 'Hybrid', e.capacity, 0)) AS seats_hybrid,
    COUNT(DISTINCT IF(e.parent_event_key IS NULL, e.host_country_key, NULL)) AS host_countries
  FROM `P1.Event` e
  JOIN `P1.Date` d ON d.date_key = e.event_start_date_key
  WHERE e.is_upcoming_at_extract = 0 AND d.date >= '2025-04-01' GROUP BY 1)
SELECT q.quarter_label, q.loaded_days, q.days,
  IFNULL(joined.n_joined, 0) AS joined,
  legacy.n + SUM(IFNULL(joined.n_joined, 0)) OVER (ORDER BY q.qstart) AS members_end,
  ev.events, ev.seats, ev.seats_inperson, ev.seats_virtual, ev.seats_hybrid, ev.host_countries
FROM q LEFT JOIN joined USING (quarter_label) LEFT JOIN ev USING (quarter_label) CROSS JOIN legacy
ORDER BY q.qstart;
