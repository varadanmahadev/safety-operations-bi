"""Save the small tables that the web app reads, so the app runs without a database."""
import pandas as pd
from config import DATA, engine

db = engine()
day = pd.read_sql("""SELECT date_id AS day, language, policy, COUNT(*) AS cases, SUM(COALESCE(decision = 'Remove', 0)) AS removed, SUM(route = 'Human review' AND within_sla IS NOT NULL) AS timed,
  SUM(route = 'Human review' AND COALESCE(within_sla, 0)) AS on_time, COUNT(weight) AS checks, ROUND(SUM(COALESCE(weight, 0)), 2) AS weight, ROUND(SUM(COALESCE(weight * correct, 0)), 2) AS weight_ok,
  SUM(mature AND COALESCE(decision = 'Remove', 0)) AS settled_removed, SUM(mature AND overturned) AS settled_overturned FROM v_case GROUP BY 1, 2, 3""", db)
day.to_csv(DATA / "app_daily.csv.gz", index=False)
queue = pd.read_csv(DATA.parent / "sql/results/18_backlog.csv")
queue.to_csv(DATA / "app_queue.csv", index=False)
# latest decisions for the checking list, with the known answer left out
pd.read_sql("""SELECT v.case_id, v.decided_at, v.language, v.policy, v.surface, v.source, v.route, v.decision, v.model_score, v.hours_to_decision FROM v_case v
  WHERE v.decided_at >= '2026-11-28' AND v.decided_at < '2026-11-30' ORDER BY v.decided_at""", db).to_csv(DATA / "app_recent.csv.gz", index=False)
print("saved", len(day), "daily rows")
