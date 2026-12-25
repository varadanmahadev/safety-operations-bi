SELECT week_start, COUNT(*) AS cases, SUM(route = 'Human review') AS sent_to_people, ROUND(100 * AVG(route = 'Human review'), 1) AS human_pct, SUM(decision = 'Remove') AS removed
FROM v_case WHERE language = 'Spanish' AND surface = 'LIVE' AND policy = 'Scams and fraud' GROUP BY week_start ORDER BY week_start;
