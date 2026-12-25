-- how many targets were missed because of each queue problem, and when the queue recovered
WITH x AS (SELECT language, date_id, within_sla FROM v_case WHERE route = 'Human review' AND within_sla IS NOT NULL)
SELECT language, IF(language = 'Italian', '12 Oct to 25 Nov', '2 Nov to 29 Nov') AS period, COUNT(*) AS reviews, SUM(within_sla = 0) AS missed, ROUND(100 * AVG(within_sla), 1) AS on_time_pct,
       SUM(within_sla = 0 AND date_id > IF(language = 'Italian', '2026-10-25', '2026-11-15')) AS missed_after_cause_ended
FROM x WHERE (language = 'Italian' AND date_id BETWEEN '2026-10-12' AND '2026-11-25') OR (language = 'Spanish' AND date_id >= '2026-11-02') GROUP BY language;
