-- Analytical Data | BigQuery Standard SQL | dataset P1
-- Run in the BigQuery console (project selected) or: bq query --use_legacy_sql=false < this_file.sql
-- Window: the Date table starts on 2025-04-01 and every query filters on date >= '2025-04-01'.
-- Q3 2026 is in progress (Date.is_loaded = 1 through 2026-09-17), so it is flagged partial downstream.
-- Output saved as: data/processed/country_reach.csv

-- 2. Share of members against share of events held, by country
--    Members use the current profile (is_current = 1). Events are top-level, held, and have a host country (virtual events have none).
WITH mem AS (
  SELECT country_key, COUNT(*) AS members FROM `P1.Member` WHERE is_current = 1 GROUP BY 1),
ev AS (
  SELECT e.host_country_key AS country_key, COUNT(*) AS events
  FROM `P1.Event` e
  JOIN `P1.Date` d ON d.date_key = e.event_start_date_key
  WHERE e.parent_event_key IS NULL AND e.host_country_key IS NOT NULL AND e.is_upcoming_at_extract = 0 AND d.date >= '2025-04-01'
  GROUP BY 1)
SELECT c.country_name, c.country_code, mem.members, IFNULL(ev.events, 0) AS events,
  ROUND(100 * mem.members / SUM(mem.members) OVER (), 2) AS member_share_pct,
  ROUND(100 * IFNULL(ev.events, 0) / SUM(IFNULL(ev.events, 0)) OVER (), 2) AS event_share_pct,
  ROUND(100 * mem.members / SUM(mem.members) OVER () - 100 * IFNULL(ev.events, 0) / SUM(IFNULL(ev.events, 0)) OVER (), 2) AS gap_pp
FROM `P1.Country` c
JOIN mem ON mem.country_key = c.country_key
LEFT JOIN ev ON ev.country_key = c.country_key
ORDER BY gap_pp DESC;
