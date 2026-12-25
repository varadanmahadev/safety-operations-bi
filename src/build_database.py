"""Load the raw files into MySQL, clean them, build the model and save each query result. Stops if a quality gate fails."""
import sys
import pandas as pd
from sqlalchemy import text
from config import DATA, ROOT, engine


def run(con, name):
    body = "\n".join(l for l in (ROOT / "sql" / name).read_text().splitlines() if not l.strip().startswith("--"))
    for s in (x.strip() for x in body.split(";")):
        if s:
            con.execute(text(s.replace(":", r"\:")))


db = engine()
with db.begin() as con:
    run(con, "01_staging.sql")
for table, file in {"stg_cases": "raw_cases.csv.gz", "stg_checks": "raw_quality_checks.csv", "stg_appeals": "raw_appeals.csv", "stg_staffing": "raw_staffing.csv"}.items():
    pd.read_csv(DATA / file, na_values=["\\N"]).to_sql(table, db, if_exists="append", index=False, chunksize=5000, method="multi")
with db.begin() as con:
    for f in ("02_clean.sql", "03_model.sql", "04_kpi_views.sql"):
        run(con, f)
with db.connect() as con:
    gate = con.execute(text("SELECT check_name, rows_found FROM dq_log WHERE action_taken = 'Must be zero' AND rows_found > 0")).all()
    if gate:
        sys.exit(f"Quality gate failed: {gate}")
    for f in sorted((ROOT / "sql").glob("[12]?_*.sql")):
        q = "\n".join(l for l in f.read_text().splitlines() if not l.startswith("--")).strip().rstrip(";")
        df = pd.DataFrame(con.execute(text(q.replace(":", r"\:"))).mappings())
        df.to_csv(ROOT / f"sql/results/{f.stem}.csv", index=False)
        print(f"\n== {f.stem} ({len(df)} rows)\n{df.head(26).to_string(index=False)}")
