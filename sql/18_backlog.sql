-- open cases at the end of each day
WITH e AS (SELECT date_id AS day, language, 1 AS n FROM v_case WHERE route = 'Human review' UNION ALL
           SELECT DATE(decided_at), language, -1 FROM v_case WHERE route = 'Human review' AND decided_at IS NOT NULL)
SELECT day, language, SUM(SUM(n)) OVER (PARTITION BY language ORDER BY day) AS open_cases FROM e GROUP BY day, language HAVING day <= '2026-11-29' ORDER BY language, day;
