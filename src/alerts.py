"""Early warnings. Each day uses only what was known that day, and is compared with the previous 8 weeks.

Limits were set on June to August, a quiet period, and judged on September to November against the planted incidents.
"""

import numpy as np
import pandas as pd
from scipy.stats import binom, poisson
from config import DATA, ROOT, engine

db = engine()
c = pd.read_sql("SELECT case_id, date_id, language, policy, surface, route, decision, within_sla, decided_at, created_at, sla_hours FROM v_case", db, parse_dates=["date_id"])
a = pd.read_sql("SELECT a.case_id, a.resolved_at, a.outcome, v.language, v.policy FROM fact_appeal a JOIN v_case v USING (case_id)", db)
days = pd.date_range(c.date_id.min(), c.date_id.max())
GAP, BASE = 7, 56
SLA_LIMIT = .80       # highest limit, in steps of 5 points, that stayed silent on missed targets from June to August
rows = []

def scan(name, count, window, p_limit, minimum, ratio):
    """count: days x groups. Flag a group when the last `window` days sit far above its own history."""
    recent, past = count.rolling(window).sum(), count.shift(GAP).rolling(BASE, min_periods=28).mean() * window
    spread = (count.rolling(7).sum().shift(GAP).rolling(BASE, min_periods=28).var() / count.rolling(7).sum().shift(GAP).rolling(BASE, min_periods=28).mean()).clip(lower=1)
    p = poisson.sf(recent / spread - 1, past.clip(lower=.5) / spread)
    hit = (p < p_limit) & (recent >= minimum) & (recent > ratio * past)
    for day, group in zip(*np.where(hit)):
        rows.append((days[day], name, " / ".join(count.columns[group]), recent.iat[day, group], past.iat[day, group]))

# 1. volume by language, policy and surface
vol = c.groupby(["date_id", "language", "policy", "surface"]).size().unstack([1, 2, 3], fill_value=0).reindex(days, fill_value=0)
scan("Volume spike", vol, 2, 1e-6, 20, 2)

# 2. overturned appeals by language and policy, counted on the day the appeal was settled
o = a[a.outcome == "Overturned"].assign(day=lambda d: d.resolved_at.dt.normalize())
ov = o.groupby(["day", "language", "policy"]).size().unstack([1, 2], fill_value=0).reindex(days, fill_value=0)
scan("Overturns rising", ov, 14, 1e-4, 6, 2)

# 3. missed targets by language, counted on the day the target passed
h = c[c.route == "Human review"].assign(due=lambda d: (d.created_at + pd.to_timedelta(d.sla_hours, unit="h")).dt.normalize())
g = h.groupby(["due", "language"]).agg(n=("case_id", "size"), ok=("within_sla", "sum")).unstack(fill_value=0).reindex(days, fill_value=0)
n3, ok3 = g["n"].rolling(3).sum(), g["ok"].rolling(3).sum()
for lang in n3:
    low = (ok3[lang] / n3[lang] < SLA_LIMIT) & (n3[lang] >= 30)
    for d in days[low & low.shift(fill_value=False)]:           # two days running, so one bad afternoon stays quiet
        if binom.cdf(ok3.at[d, lang], n3.at[d, lang], .95) < .001:
            rows.append((d, "Target missed", lang, round(100 * ok3.at[d, lang] / n3.at[d, lang], 1), 95.0))

r = pd.DataFrame(rows, columns=["day", "alert", "group", "observed", "expected"]).sort_values(["alert", "group", "day"])
r["episode"] = ((r.group != r.group.shift()) | (r.alert != r.alert.shift()) | (r.day.diff().dt.days > 7)).cumsum()
ep = r.groupby("episode").agg(first_alert=("day", "min"), last_alert=("day", "max"), days_flagged=("day", "nunique"), alert=("alert", "first"), group=("group", "first"),
                              observed=("observed", "first"), expected=("expected", "first")).sort_values("first_alert").reset_index(drop=True)
TRUE = [("1 Model release", "2026-09-14", "2026-11-02", "Overturns rising", ["German / Harassment and bullying", "Polish / Harassment and bullying"]),
        ("2 Staff shortage", "2026-10-12", "2026-11-05", "Target missed", ["Italian"]), ("3 Scam wave", "2026-11-02", "2026-11-30", None, ["Spanish / Scams and fraud / LIVE", "Spanish"])]
ep["incident"] = ""
for name, a0, a1, kind, groups in TRUE:
    ep.loc[ep.first_alert.between(a0, a1) & ep.group.isin(groups) & ((ep.alert == kind) if kind else True), "incident"] = name
ep["days_to_detect"] = [(f - pd.Timestamp(next(t[1] for t in TRUE if t[0] == i))).days if i else np.nan for f, i in zip(ep.first_alert, ep.incident)]
ep.to_csv(DATA / "alerts.csv", index=False)
print(ep.to_string())
q = ep[ep.first_alert < "2026-09-01"]; t = ep[ep.first_alert >= "2026-09-01"]
print("quiet period alerts:", len(q), "| test period:", len(t), "true", (t.incident != "").sum(), "false", (t.incident == "").sum())
