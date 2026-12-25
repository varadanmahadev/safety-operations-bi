"""Rank decisions by how likely they are to be wrong, so quality checkers look at the right ones first."""
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler
from config import MODELS, engine

NUM, CAT = ["model_score", "edge", "hours_to_decision"], ["route", "policy", "language", "surface", "source", "decision"]
q = pd.read_sql("SELECT v.*, q.checked_at FROM v_case v JOIN fact_check q USING (case_id) ORDER BY v.decided_at", engine())
q["model_score"], q["hours_to_decision"], q["weight"] = q.model_score.astype(float), q.hours_to_decision.astype(float), q.weight.astype(float)
q["edge"] = np.where(q.decision == "Remove", 1 - q.model_score, q.model_score)      # how strongly the score disagrees with the decision
q["wrong"] = 1 - q.correct
cut = pd.Timestamp("2026-09-28")
tr, te = q[q.checked_at < cut], q[q.decided_at >= cut]        # train only on checks finished before the test period starts
gb = make_pipeline(ColumnTransformer([("c", OrdinalEncoder(), CAT)], remainder="passthrough"), HistGradientBoostingClassifier(max_iter=150, learning_rate=.05, max_leaf_nodes=8, min_samples_leaf=60, l2_regularization=5, categorical_features=list(range(len(CAT))), random_state=0))
lr = make_pipeline(ColumnTransformer([("c", OneHotEncoder(), CAT), ("n", StandardScaler(), NUM)]), LogisticRegression(C=.3, max_iter=2000))
out = {}
for name, m in {"Gradient boosting": gb, "Logistic regression": lr}.items():
    key = {f"{m.steps[-1][0]}__sample_weight": tr.weight / tr.weight.mean()}
    m.fit(tr[CAT + NUM], tr.wrong, **key); p = m.predict_proba(te[CAT + NUM])[:, 1]
    o = np.argsort(-p, kind="stable"); w, y = te.weight.to_numpy()[o], te.wrong.to_numpy()[o]
    share, found = np.cumsum(w) / w.sum(), np.cumsum(w * y) / (w * y).sum()
    at = lambda s: float(np.interp(s, share, found))
    out[name] = {"auc": roc_auc_score(te.wrong, p, sample_weight=te.weight), "errors_found_at_10pct": at(.1), "errors_found_at_20pct": at(.2), "errors_found_at_30pct": at(.3)}
    if name == "Gradient boosting":
        pd.DataFrame({"checked_pct": range(0, 101, 5), "errors_found_pct": [100 * at(s / 100) for s in range(0, 101, 5)]}).round(1).to_csv(MODELS / "check_gains.csv", index=False)
# today's sampling checks people's decisions more often than the model's. what does that find for the same effort?
rate = np.where(te.route == "Human review", .12, .045); rate = rate * .10 / np.average(rate, weights=te.weight)
today = float((te.weight * te.wrong * rate).sum() / (te.weight * te.wrong).sum())
res = {"errors_found_at_10pct_todays_sampling": today, "train_checks": len(tr), "test_checks": len(te), "test_error_rate": float(np.average(te.wrong, weights=te.weight)), "models": out}
(MODELS / "check_metrics.json").write_text(json.dumps(res, indent=2)); joblib.dump(gb, MODELS / "check_model.joblib", compress=3)
print(json.dumps(res, indent=1))

# what would happen at other auto-remove thresholds, estimated from the checked cases
rows = []
model_cases = q[q.source != "Trusted flagger"]
for pol, g in [("All policies", model_cases), *model_cases.groupby("policy")]:
    bad, s, w = (g.correct_decision == "Remove").to_numpy(), g.model_score.to_numpy(), g.weight.to_numpy()
    for th in np.arange(.70, .961, .01):
        r_ = s >= th; k = s < .16
        rows.append((pol, round(th, 2), 100 * (w * bad * r_).sum() / (w * r_).sum(), 100 * (w * bad * r_).sum() / (w * bad).sum(), 100 * (w * ~r_ * ~k).sum() / w.sum(), int(r_.sum())))
pd.DataFrame(rows, columns=["policy", "threshold", "precision_pct", "violations_caught_pct", "sent_to_people_pct", "checks"]).round({"precision_pct": 1, "violations_caught_pct": 1, "sent_to_people_pct": 1}).to_csv(MODELS / "threshold_curve.csv", index=False)
