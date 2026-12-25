"""Simulate six months of content moderation operations.

Nothing here is real platform data. Three incidents and several data faults are planted on purpose,
so the reporting and the alerts can be checked against a known answer (data/simulation_key.csv).
"""
import numpy as np
import pandas as pd
from config import DATA

rng = np.random.default_rng(42)
START, DAYS = pd.Timestamp("2026-06-01"), 182
LANG = {"English": .30, "Spanish": .15, "German": .13, "French": .13, "Italian": .10, "Arabic": .08, "Polish": .06, "Dutch": .05}
POLICY = {  # share, violation rate, auto-remove threshold, severity
    "Scams and fraud": (.19, .60, .86, "Medium"), "Harassment and bullying": (.18, .50, .90, "Medium"), "Sensitive and mature": (.17, .58, .86, "Medium"),
    "Spam and fake engagement": (.16, .66, .84, "Low"), "Regulated goods": (.10, .60, .86, "Medium"), "Hate speech": (.09, .48, .91, "High"),
    "Dangerous activities": (.07, .50, .90, "High"), "Youth safety": (.04, .55, .88, "High")}
SURFACE = {"Video": .62, "Comment": .24, "LIVE": .14}
KEEP_BELOW = 0.16
SLA_HOURS = {"High": 4, "Medium": 12, "Low": 24}

# volume by day: weekly rhythm, slow growth, and incident 3 (scam wave on Spanish LIVE)
frames = []
for d in range(DAYS):
    day = START + pd.Timedelta(d, "D")
    n = rng.poisson(1060 * (1 + .0006 * d) * [.96, .95, .97, 1.0, 1.05, 1.06, 1.01][day.weekday()])
    f = pd.DataFrame({"language": rng.choice(list(LANG), n, p=list(LANG.values())), "policy": rng.choice(list(POLICY), n, p=[v[0] for v in POLICY.values()]),
                      "surface": rng.choice(list(SURFACE), n, p=list(SURFACE.values()))})
    f["wave"] = False
    if pd.Timestamp("2026-11-02") <= day <= pd.Timestamp("2026-11-15"):
        w = rng.poisson(70)
        f = pd.concat([f, pd.DataFrame({"language": "Spanish", "policy": "Scams and fraud", "surface": "LIVE", "wave": True}, index=range(w))])
    hour = rng.choice(24, len(f), p=(h := np.array([3, 2, 2, 2, 2, 2, 3, 4, 4, 4, 4, 5, 5, 5, 5, 5, 6, 7, 8, 8, 7, 6, 5, 4])) / h.sum())
    f["created_at"] = day + pd.to_timedelta(hour * 3600 + rng.integers(0, 3600, len(f)), unit="s")
    frames.append(f)
c = pd.concat(frames, ignore_index=True).sort_values("created_at", ignore_index=True)
n = len(c)
c["source"] = rng.choice(["Model", "User report", "Trusted flagger"], n, p=[.84, .15, .01])
c["model_version"] = np.select([c.created_at < "2026-09-14", c.created_at < "2026-10-19"], ["v4.0", "v4.1"], "v4.2")
c["severity"] = c.policy.map(lambda p: POLICY[p][3])

# the right answer and the model's score. Incident 1: v4.1 overscores harmless harassment cases in German and Polish
truth = rng.random(n) < np.where(c.wave, .85, c.policy.map(lambda p: POLICY[p][1]))
blind = rng.random(n) < .035  # cases the model simply gets wrong
score = np.where(truth ^ blind, rng.beta(7, .75, n), rng.beta(.62, 4.2, n))
weak = c.language.isin(["Arabic", "Polish", "Dutch"]).to_numpy()
score = np.where(weak, .93 * score + .07 * rng.random(n), score)
bad = ((c.model_version == "v4.1") & c.language.isin(["German", "Polish"]) & (c.policy == "Harassment and bullying")).to_numpy()
score = np.where(bad & ~truth & (rng.random(n) < .36), rng.beta(14, 1, n), score)
score = np.where(c.wave & truth & (rng.random(n) < .55), rng.uniform(.3, .84, n), score)
c["model_score"] = score.round(4)
hi = c.policy.map(lambda p: POLICY[p][2]).to_numpy()
c["route"] = np.select([score >= hi, score < KEEP_BELOW], ["Auto remove", "Auto keep"], "Human review")
human = (c.route == "Human review").to_numpy()
c.loc[c.source == "Trusted flagger", "route"] = "Human review"
human = (c.route == "Human review").to_numpy()

# human queues: one per language, worked hour by hour, most urgent first. Incident 2: Italian team short-staffed
decided = c.created_at + pd.to_timedelta(np.where(c.route == "Auto remove", rng.exponential(70, n), rng.exponential(45, n)) + 4, unit="s")
c["priority"] = np.where(c.source == "Trusted flagger", 0, c.severity.map({"High": 1, "Medium": 2, "Low": 3}))
hours = pd.date_range(START, START + pd.Timedelta(DAYS + 3, "D"), freq="h")
staff_rows, shift = [], np.array([.55, .5, .5, .5, .5, .6, .9, 1.1, 1.2, 1.2, 1.2, 1.2, 1.2, 1.2, 1.2, 1.2, 1.2, 1.2, 1.2, 1.2, 1.1, 1.0, .8, .65])
start_h = ((c.created_at - START).dt.total_seconds() // 3600).astype(int).to_numpy()
fin = np.full(n, np.nan)
for lang in LANG:
    ix = np.where(human & (c.language == lang).to_numpy() & ~c.wave.to_numpy())[0]
    base = len(ix) / (DAYS * 24) * 1.16
    ix = np.where(human & (c.language == lang).to_numpy())[0]
    queue, ptr, pr, carry = [], 0, c.priority.to_numpy(), 0.0
    for h, ts in enumerate(hours):
        cap = base * shift[ts.hour] / shift.mean() * (0.93 if ts.weekday() >= 5 else 1.03)
        if lang == "Italian" and pd.Timestamp("2026-10-12") <= ts < pd.Timestamp("2026-10-26"):
            cap *= .62
        while ptr < len(ix) and start_h[ix[ptr]] <= h:
            queue.append(ix[ptr]); ptr += 1
        carry = min(carry + cap, cap + 1); take = int(carry); carry -= take if queue else 0
        if queue:
            queue.sort(key=lambda i: (pr[i], i))
            done, queue = queue[:take], queue[take:]
            for i in done:
                fin[i] = max((ts - START).total_seconds() + rng.uniform(0, 3600), (c.created_at.iat[i] - START).total_seconds() + rng.uniform(90, 900))
        staff_rows.append((ts, lang, cap))
fin_ts = START + pd.to_timedelta(fin, unit="s")
c["decided_at"] = decided.where(~human, pd.Series(fin_ts, index=c.index)).dt.round("s")
c.loc[c.decided_at >= "2026-11-30", "decided_at"] = pd.NaT                       # the extract stops at midnight on 30 November
err = np.where(c.policy.isin(["Hate speech", "Harassment and bullying"]), .085, .05) + np.where(weak, .03, 0)
h_dec = np.where(rng.random(n) < err, ~truth, truth)
removed = np.select([c.route == "Auto remove", c.route == "Auto keep"], [True, False], h_dec).astype(bool)
c["decision"] = np.where(c.decided_at.isna(), None, np.where(removed, "Remove", "Keep"))
c["reviewer_id"] = np.where(human, c.language.str[:2].str.upper() + "-" + pd.Series(rng.integers(1, 15, n)).astype(str).str.zfill(2), None)
c["case_id"] = np.arange(1, n + 1) + 10_000_000

# quality checks: a stratified random sample, checked by a second reviewer
p_qa = np.select([c.route == "Auto remove", c.route == "Auto keep"], [.045, .045], .12)
qa = c[(rng.random(n) < p_qa) & c.decision.notna()].copy()
qa["correct_decision"] = np.where(truth[qa.index], "Remove", "Keep")
qa["checked_at"] = (qa.decided_at + pd.to_timedelta(rng.uniform(1, 5, len(qa)), unit="D")).dt.round("s")

# appeals: creators challenge removals, more often when the removal was wrong
rem = c[c.decision == "Remove"]
wrong = ~truth[rem.index]
ap = rem[rng.random(len(rem)) < np.where(wrong, .34, .035)].copy()
w = ~truth[ap.index]
ap["outcome"] = np.where(rng.random(len(ap)) < np.where(w, .88, .05), "Overturned", "Upheld")
ap["appealed_at"] = (ap.decided_at + pd.to_timedelta(rng.exponential(1.6, len(ap)) + .05, unit="D")).dt.round("s")
ap["resolved_at"] = (ap.appealed_at + pd.to_timedelta(rng.gamma(2, .55, len(ap)), unit="D")).dt.round("s")

# what creators wrote in the appeal box (written for this project, no real users)
NOTES = {"Joking with friends": ["we are friends and this was a joke", "just banter with my mate about the football", "my friend knows I am joking, we always talk like this", "it was teasing between friends, nobody was upset"],
         "Quoting someone else": ["I was quoting a message that was sent to me", "I repeated the insult to show what I get every day", "this is a quote from a film"],
         "News or education": ["this is a news report", "I am a teacher and this is for education", "I was warning people about this, not promoting it"],
         "Says it is original": ["this is my own work", "I made this myself, it is not spam", "I run a small shop and this is my real product"],
         "No clear reason": ["please check again", "I did nothing wrong", "why was this removed", "unfair"]}
r2 = np.random.default_rng(7)
usual, incident = [.12, .14, .16, .20, .38], [.61, .12, .06, .03, .18]
hit = (bad & ~truth)[ap.index]
theme = [r2.choice(list(NOTES), p=incident if h else usual) for h in hit]
ap["creator_note"] = [r2.choice(NOTES[t]) for t in theme]
# the extract is taken at midnight on 30 November, so nothing later can be in it
ap = ap[ap.appealed_at < "2026-11-30"].copy()
ap.loc[ap.resolved_at >= "2026-11-30", ["resolved_at", "outcome"]] = [pd.NaT, None]

staff = pd.DataFrame(staff_rows, columns=["ts", "language", "capacity"])
staff = staff.assign(work_date=staff.ts.dt.date).groupby(["work_date", "language"], as_index=False).capacity.sum()
staff["capacity_cases"] = staff.capacity.round(1)

pd.DataFrame({"case_id": c.case_id, "should_remove": truth.astype(int), "incident": np.select([bad, c.wave], ["1 Model release", "3 Scam wave"],
    np.where((c.language == "Italian") & human & c.created_at.between("2026-10-12", "2026-10-26"), "2 Staff shortage", ""))}).to_csv(DATA / "simulation_key.csv", index=False)

# faults a real pipeline would have to catch
raw = c[["case_id", "created_at", "decided_at", "language", "policy", "severity", "surface", "source", "model_version", "model_score", "route", "decision", "reviewer_id"]].copy()
tz = human & c.created_at.between("2026-08-10", "2026-08-13").to_numpy() & c.language.isin(["English", "Dutch"]).to_numpy()
raw.loc[tz, "decided_at"] -= pd.Timedelta(1, "h")                                   # logged in the wrong time zone
raw.loc[rng.choice(n, 420, replace=False), "policy"] = None                          # missing policy
messy = rng.choice(n, 900, replace=False); raw.loc[messy, "language"] = raw.language.iloc[messy].str.lower() + " "
dup = raw[raw.created_at.dt.date == pd.Timestamp("2026-07-22").date()]               # one day loaded twice
raw = pd.concat([raw, dup], ignore_index=True).sort_values("created_at", kind="stable")
raw.to_csv(DATA / "raw_cases.csv.gz", index=False, na_rep="\\N")
qa = qa[qa.checked_at < "2026-11-30"]
qa[["case_id", "checked_at", "correct_decision"]].to_csv(DATA / "raw_quality_checks.csv", index=False)
ap[["case_id", "appealed_at", "resolved_at", "outcome", "creator_note"]].to_csv(DATA / "raw_appeals.csv", index=False)
staff[staff.work_date.astype(str) < "2026-11-30"][["work_date", "language", "capacity_cases"]].to_csv(DATA / "raw_staffing.csv", index=False)
print(len(raw), "case rows,", len(qa), "checks,", len(ap), "appeals")
if __name__ == "__main__":
    tt = truth; au = ~human
    print(c.route.value_counts(normalize=True).round(3).to_dict(), "undecided", c.decision.isna().sum())
    print("auto precision", round(tt[(c.route == "Auto remove")].mean(), 4), "auto keep miss", round(tt[c.route == "Auto keep"].mean(), 4), "human err", round((h_dec != tt)[human].mean(), 3))
    lag = (c.decided_at - c.created_at).dt.total_seconds() / 3600; ok = lag <= c.severity.map(SLA_HOURS)
    print(pd.DataFrame({"m": c.created_at.dt.to_period("M"), "l": c.language, "ok": ok})[human].pivot_table(index="l", columns="m", values="ok").round(2).to_string())
    print("appeal rate", round(len(ap) / len(rem), 4), "overturn", round((ap.outcome == "Overturned").mean(), 3))
