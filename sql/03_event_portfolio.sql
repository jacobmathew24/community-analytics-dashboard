-- Analytical Data | BigQuery Standard SQL | dataset P1
-- Run in the BigQuery console (project selected) or: bq query --use_legacy_sql=false < this_file.sql
-- Window: the Date table starts on 2025-04-01 and every query filters on date >= '2025-04-01'.
-- Q3 2026 is in progress (Date.is_loaded = 1 through 2026-09-17), so it is flagged partial downstream.
-- Output saved as: data/processed/event_types.csv (first query) and data/processed/organizers.csv (second query)

-- 3. Event portfolio: by type (flagship events carry no capacity, their sessions do) and by organiser
SELECT e.event_type AS name, COUNT(*) AS events, SUM(e.capacity) AS seats, ROUND(AVG(e.capacity), 1) AS avg_seats
FROM `P1.Event` e JOIN `P1.Date` d ON d.date_key = e.event_start_date_key
WHERE e.event_type != 'Flagship Event' AND e.is_upcoming_at_extract = 0 AND d.date >= '2025-04-01' GROUP BY 1
ORDER BY avg_seats DESC;

SELECT e.organizer_type AS name, COUNT(*) AS events
FROM `P1.Event` e JOIN `P1.Date` d ON d.date_key = e.event_start_date_key
WHERE e.parent_event_key IS NULL AND e.is_upcoming_at_extract = 0 AND d.date >= '2025-04-01' GROUP BY 1
ORDER BY events DESC;
