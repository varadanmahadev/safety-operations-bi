-- data quality log: what was found and what was done about it
DROP TABLE IF EXISTS dq_log, clean_cases, bad_clock;
CREATE TABLE dq_log (check_no INT PRIMARY KEY, check_name VARCHAR(70), rows_found INT, action_taken VARCHAR(120));

INSERT INTO dq_log SELECT 1, 'Same case loaded more than once', COUNT(*) - COUNT(DISTINCT case_id), 'Kept the first copy' FROM stg_cases;
INSERT INTO dq_log SELECT 2, 'Language typed inconsistently', COUNT(DISTINCT case_id), 'Trimmed and matched to the standard name' FROM stg_cases
  WHERE BINARY language <> BINARY CONCAT(UPPER(LEFT(TRIM(language), 1)), SUBSTRING(TRIM(language), 2)) OR LENGTH(language) <> LENGTH(TRIM(language));
INSERT INTO dq_log SELECT 3, 'Policy missing', COUNT(DISTINCT case_id), 'Kept and labelled Unknown' FROM stg_cases WHERE policy IS NULL;
INSERT INTO dq_log SELECT 4, 'Decided before it was created', COUNT(DISTINCT case_id), 'Traced to a one-hour clock error, see the next check' FROM stg_cases WHERE decided_at < created_at;

-- a clock error hits a whole day and team, but only shows as negative time on the quick cases.
-- so flag the day and team, then correct every human decision in it
CREATE TABLE bad_clock AS
SELECT DATE(created_at) AS work_date, TRIM(LOWER(language)) AS lang, AVG(decided_at < created_at) AS negative_share
FROM stg_cases WHERE route = 'Human review' GROUP BY 1, 2 HAVING negative_share > 0.05;

CREATE TABLE clean_cases AS
WITH one AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY case_id ORDER BY row_id) AS copy_no FROM stg_cases)
SELECT o.case_id, o.created_at, IF(b.lang IS NULL, o.decided_at, o.decided_at + INTERVAL 1 HOUR) AS decided_at, b.lang IS NOT NULL AS clock_fixed,
       IF(TRIM(LOWER(o.language)) = 'live', 'LIVE', CONCAT(UPPER(LEFT(TRIM(o.language), 1)), LOWER(SUBSTRING(TRIM(o.language), 2)))) AS language,
       COALESCE(o.policy, 'Unknown') AS policy, o.severity, o.surface, o.source, o.model_version, o.model_score, o.route, o.decision, o.reviewer_id
FROM one o LEFT JOIN bad_clock b ON b.work_date = DATE(o.created_at) AND b.lang = TRIM(LOWER(o.language)) AND o.route = 'Human review'
WHERE o.copy_no = 1;

INSERT INTO dq_log SELECT 5, 'Human decisions logged one hour early', SUM(clock_fixed), 'Added one hour for the affected days and teams' FROM clean_cases;
INSERT INTO dq_log SELECT 6, 'Still decided before created, after fixes', COUNT(*), 'Must be zero' FROM clean_cases WHERE decided_at < created_at;
INSERT INTO dq_log SELECT 7, 'Appeals with no matching removal', COUNT(*), 'Must be zero' FROM stg_appeals a LEFT JOIN clean_cases c ON c.case_id = a.case_id AND c.decision = 'Remove' WHERE c.case_id IS NULL;
INSERT INTO dq_log SELECT 8, 'Quality checks with no matching decision', COUNT(*), 'Must be zero' FROM stg_checks q LEFT JOIN clean_cases c ON c.case_id = q.case_id AND c.decision IS NOT NULL WHERE c.case_id IS NULL;
