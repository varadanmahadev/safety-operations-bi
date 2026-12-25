import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).parent
CYAN, RED, GREY, WHITE = "#25f4ee", "#fe2c55", "#7a7a85", "#ffffff"
st.set_page_config(page_title="Safety Operations Monitor", page_icon="🛡️", layout="wide")


@st.cache_data
def load():
    d = ROOT / "data"
    return (pd.read_csv(d / "app_daily.csv.gz", parse_dates=["day"]), pd.read_csv(d / "app_queue.csv", parse_dates=["day"]), pd.read_csv(d / "alerts.csv", parse_dates=["first_alert", "last_alert"]).fillna({"incident": ""}),
            pd.read_csv(d / "app_recent.csv.gz", parse_dates=["decided_at"]), pd.read_csv(ROOT / "models/threshold_curve.csv"), json.loads((ROOT / "models/check_metrics.json").read_text()))


@st.cache_resource
def model():
    return joblib.load(ROOT / "models/check_model.joblib")


daily, queue, alerts, recent, curve, metrics = load()


def chart(traces, height=300, percent=False, x_title=None):
    f = go.Figure(traces)
    f.update_layout(height=height, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#d6d6dc"), legend=dict(orientation="h", y=1.12, x=0), hovermode="x unified")
    f.update_yaxes(gridcolor="#2c2c33", ticksuffix="%" if percent else "", rangemode="tozero"); f.update_xaxes(showgrid=False, title=x_title)
    st.plotly_chart(f, width="stretch", config={"displayModeBar": False})


line = lambda x, y, name, c: go.Scatter(x=x, y=y, name=name, mode="lines", line=dict(color=c, width=2.5))


def scores(t):
    return {"Cases": t.cases.sum(), "on_time": 100 * t.on_time.sum() / max(t.timed.sum(), 1), "accuracy": 100 * t.weight_ok.sum() / t.weight.sum() if t.weight.sum() else np.nan,
            "overturned": 1000 * t.settled_overturned.sum() / t.settled_removed.sum() if t.settled_removed.sum() else np.nan}


st.title("Safety operations monitor")
st.caption("Simulated moderation data, 1 June to 29 November 2026. An independent project, not made by or for TikTok.")
today_tab, limit_tab, check_tab = st.tabs(["Morning view", "Change the removal limit", "What to check first"])

with today_tab:
    a, b, _ = st.columns([1, 1, 2])
    day = pd.Timestamp(a.date_input("Pretend today is", pd.Timestamp("2026-11-08"), min_value=pd.Timestamp("2026-07-06"), max_value=pd.Timestamp("2026-11-29")))
    lang = b.selectbox("Language", ["All languages", *sorted(daily.language.unique())])
    d = daily if lang == "All languages" else daily[daily.language == lang]
    week, before = d[(d.day > day - pd.Timedelta(7, "D")) & (d.day <= day)], d[(d.day > day - pd.Timedelta(35, "D")) & (d.day <= day - pd.Timedelta(7, "D"))]
    now, old = scores(week), scores(before)
    k = st.columns(4)
    k[0].metric("Cases, last 7 days", f"{now['Cases']:,.0f}", f"{100 * (now['Cases'] / (old['Cases'] / 4) - 1):+.0f}% on the 4 weeks before", delta_color="off")
    k[1].metric("Human reviews on time", f"{now['on_time']:.1f}%", f"{now['on_time'] - old['on_time']:+.1f} points")
    k[2].metric("Accuracy (estimated)", f"{now['accuracy']:.1f}%", f"{now['accuracy'] - old['accuracy']:+.1f} points")
    q = queue[queue.day <= day]
    q = (q if lang == "All languages" else q[q.language == lang]).groupby("day").open_cases.sum()
    k[3].metric("Open human reviews", f"{q.iloc[-1]:,.0f}", f"{q.iloc[-1] - q.iloc[-8]:+,.0f} in a week", delta_color="inverse")
    st.caption("On-time and accuracy figures use everything recorded up to 29 November, so a real morning view would show slightly fewer finished cases.")
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("Open human reviews")
        chart([line(q.index[-60:], q.values[-60:], "Open cases", CYAN)])
    with right:
        st.subheader("Alerts")
        live = alerts[(alerts.first_alert <= day) & (alerts.last_alert >= day - pd.Timedelta(3, "D"))]
        if lang != "All languages":
            live = live[live.group.str.startswith(lang)]
        if live.empty:
            st.success("Nothing unusual right now.")
        for _, r in live.iterrows():
            seen = f"{r.observed:.0f}% on time, against a usual 95%" if r.alert == "Target missed" else f"{r.observed:.0f} cases when it fired, against a usual {r.expected:.0f}"
            st.error(f"**{r.alert}: {r.group.replace(' / ', ', ')}**  \n{seen}. First seen {r.first_alert:%d %B}.")

with limit_tab:
    st.write("The model removes a post without a person when its score passes a limit. Move the limit to see what it costs.")
    a, b = st.columns([1, 2], gap="large")
    pol = a.selectbox("Policy", curve.policy.unique())
    t = curve[curve.policy == pol].set_index((100 * curve[curve.policy == pol].threshold).round().astype(int))
    lim = b.slider("Score needed to remove automatically", int(t.index.min()), int(t.index.max()), 84)
    row = t.loc[lim]
    k = st.columns(4)
    k[0].metric("Automatic removals that are right", f"{row.precision_pct:.1f}%")
    k[1].metric("Violations removed automatically", f"{row.violations_caught_pct:.0f}%")
    k[2].metric("Cases sent to people", f"{row.sent_to_people_pct:.0f}%")
    k[3].metric("Quality checks behind this", f"{row.checks:,.0f}")
    chart([line(t.index, t.precision_pct, "Removals that are right", WHITE), line(t.index, t.violations_caught_pct, "Violations removed", CYAN), line(t.index, t.sent_to_people_pct, "Sent to people", RED),
           go.Scatter(x=[lim, lim], y=[0, 100], mode="lines", line=dict(color=GREY, dash="dot"), showlegend=False, hoverinfo="skip")], 340, True, "Score needed to remove automatically")
    st.info("A stricter limit sends many more cases to people but hardly changes how often removals are right. The wrong removals score as high as the right ones, so better training examples would help more than a stricter limit.")
    st.caption("This is an estimate from past checks. It assumes the same limit for every case and does not include cases sent in by trusted flaggers.")

with check_tab:
    m = metrics["models"]["Gradient boosting"]
    st.write(f"The model ranks decisions by the chance that they are wrong. In testing, the riskiest 10% held {m['errors_found_at_10pct']:.0%} of the errors. Today's sampling would find {metrics['errors_found_at_10pct_todays_sampling']:.0%} with the same effort.")
    a, b, c = st.columns(3)
    who = a.selectbox("Decided by", ["Everyone", "People", "Model"])
    pick = b.selectbox("Policy ", ["All policies", *sorted(recent.policy.unique())])
    size = c.slider("Checks the team can do today", 20, 200, 50, 10)
    x = recent.assign(edge=np.where(recent.decision == "Remove", 1 - recent.model_score, recent.model_score))
    x["chance"] = 100 * model().predict_proba(x)[:, 1]
    x = x[(x.route == "Human review") if who == "People" else (x.route != "Human review") if who == "Model" else x.route.notna()]
    x = x if pick == "All policies" else x[x.policy == pick]
    top = x.nlargest(size, "chance")
    if top.empty:
        st.info("No decisions match. Try another policy.")
    else:
        st.write(f"**{len(top)} decisions to check**, from {len(x):,} made on 28 and 29 November. About {top.chance.sum() / 100:.0f} are likely to be wrong. A random {len(top)} would hold about {len(top) * x.chance.mean() / 100:.0f}.")
        st.dataframe(pd.DataFrame({"Chance it is wrong": top.chance, "Case": top.case_id.astype(str), "Language": top.language, "Policy": top.policy, "Surface": top.surface, "Decided by": np.where(top.route == "Human review", "Person", "Model"),
                                   "Decision": top.decision, "Model score": top.model_score}), hide_index=True, width="stretch", height=420,
                     column_config={"Chance it is wrong": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100), "Model score": st.column_config.NumberColumn(format="%.2f")})
        st.caption("Keep a small random sample going as well. It is the only fair way to measure overall accuracy.")
