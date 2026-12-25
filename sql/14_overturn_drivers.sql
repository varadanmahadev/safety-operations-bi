-- overturns rose after 14 September. compare the five weeks before with the five weeks of v4.1 and rank who drove it.
-- contribution = change in that group's overturns per 1,000 removals across the whole platform, so the rows add up
WITH x AS (SELECT IF(date_id < '2026-09-14', 'before', 'during') AS period, language, policy, decision = 'Remove' AS removed, overturned FROM v_case WHERE date_id BETWEEN '2026-08-10' AND '2026-10-18'),
     t AS (SELECT period, SUM(removed) AS removals FROM x GROUP BY period),
     g AS (SELECT language, policy, SUM(IF(period = 'before', overturned, 0)) AS o0, SUM(IF(period = 'during', overturned, 0)) AS o1, SUM(period = 'before' AND removed) AS r0, SUM(period = 'during' AND removed) AS r1 FROM x GROUP BY language, policy),
     k AS (SELECT g.*, 1000 * o1 / (SELECT removals FROM t WHERE period = 'during') - 1000 * o0 / (SELECT removals FROM t WHERE period = 'before') AS contribution FROM g)
SELECT language, policy, r0 AS removals_before, r1 AS removals_during, o0 AS overturned_before, o1 AS overturned_during, ROUND(contribution, 2) AS contribution, ROUND(100 * contribution / SUM(contribution) OVER (), 1) AS share_of_rise_pct,
       RANK() OVER (ORDER BY contribution DESC) AS driver_rank FROM k ORDER BY driver_rank LIMIT 12;
