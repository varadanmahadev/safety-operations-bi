"""Build the Power BI project from the MySQL views, the alert log and the model results."""
import json
import re
import shutil
import pandas as pd
from config import DATA, MODELS, ROOT, engine
from pbi import *

PB, NAME = ROOT / "powerbi", "SafetyOperations"
SM, RP = PB / f"{NAME}.SemanticModel", PB / f"{NAME}.Report"
for old in (SM, RP):
    shutil.rmtree(old, ignore_errors=True)
db = engine()
res = lambda k: pd.read_csv(ROOT / f"sql/results/{k}.csv")
iso = lambda s: pd.to_datetime(s).dt.strftime("%Y-%m-%d")

# ---------- data ----------
cases = pd.read_sql("""SELECT date_id AS `Day`, language AS `Language`, policy AS `Policy`, surface AS `Surface`, route AS `Route`, COUNT(*) AS `Case Count`, SUM(COALESCE(decision = 'Remove', 0)) AS `Removed`,
  SUM(IF(route = 'Human review' AND within_sla IS NOT NULL, 1, 0)) AS `Timed`, SUM(IF(route = 'Human review', COALESCE(within_sla, 0), 0)) AS `On Time`,
  SUM(mature AND COALESCE(decision = 'Remove', 0)) AS `Settled Removed`, SUM(mature AND overturned) AS `Settled Overturned`,
  COUNT(weight) AS `Checks`, SUM(COALESCE(correct, 0)) AS `Correct`, ROUND(SUM(COALESCE(weight, 0)), 2) AS `Weight`, ROUND(SUM(COALESCE(weight * correct, 0)), 2) AS `Weight Correct`
  FROM v_case GROUP BY 1, 2, 3, 4, 5""", db)
cases["Day"] = iso(cases.Day)
num = list(cases.columns[5:])
cases[num] = cases[num].astype(float)
dates = pd.read_sql("SELECT date_id AS `Day`, week_start AS `Week`, model_version AS `Model Version` FROM dim_date", db)
dates["Month"], dates["Month Order"] = pd.to_datetime(dates.Day).dt.strftime("%B"), pd.to_datetime(dates.Day).dt.month
dates["Day"], dates["Week"] = iso(dates.Day), iso(dates.Week)
queue = res("18_backlog").rename(columns={"day": "Day", "language": "Language", "open_cases": "Open Cases"})
cap = pd.read_sql("SELECT date_id AS `Day`, language AS `Language`, capacity_cases AS `Capacity` FROM fact_staffing JOIN dim_language USING (language_id)", db)
cap["Day"], cap["Capacity"] = iso(cap.Day), cap.Capacity.astype(float)
queue = cap.merge(queue, how="left").fillna({"Open Cases": 0})
drv = res("14_overturn_drivers").head(8)
drivers = pd.DataFrame({"Group": drv.language + ", " + drv.policy.str.lower(), "Added": drv.contribution, "Rank": range(1, len(drv) + 1)})
rel = res("15_release_check").pivot(index="model_version", columns="language_group", values="precision_pct").reset_index()
release = pd.DataFrame({"Version": rel.model_version, "Two": rel["German and Polish"], "Rest": rel["Other languages"]})
th = res("21_appeal_themes")
themes = pd.DataFrame({"Theme": th.note_theme, "Problem": th.problem_pct, "Rest": th.everyone_else_pct})
al = pd.read_csv(DATA / "alerts.csv", parse_dates=["first_alert", "last_alert"]).fillna({"incident": ""})
fmt = lambda r, k: f"{r[k]:.0f}% on time" if r.alert == "Target missed" else f"{r[k]:.0f}"
WHAT = {"1 Model release": "Model release v4.1", "2 Staff shortage": "Staff shortage", "3 Scam wave": "Scam wave"}
alerts = pd.DataFrame({"First Seen": iso(al.first_alert), "Alert": al.alert, "Where": al.group.str.replace(" / ", ", "), "Seen": [fmt(r, "observed") for _, r in al.iterrows()],
                       "Usual": [fmt(r, "expected") for _, r in al.iterrows()], "Days Flagged": al.days_flagged, "Cause": al.incident.map(WHAT).fillna("Nothing found")})
g = pd.read_csv(MODELS / "check_gains.csv")
gains = pd.DataFrame({"Checked": g.checked_pct, "Found": g.errors_found_pct, "Random": g.checked_pct})
thr = pd.read_csv(MODELS / "threshold_curve.csv").rename(columns={"policy": "Policy", "threshold": "Cut", "precision_pct": "Precision", "violations_caught_pct": "Caught", "sent_to_people_pct": "People"}).drop(columns="checks")
thr["Cut"] = (100 * thr.Cut).round().astype(int)
dq = res("10_data_quality").rename(columns={"check_no": "No", "check_name": "Check", "rows_found": "Rows Found", "action_taken": "What was done"})
met = json.loads((MODELS / "check_metrics.json").read_text()); gb = met["models"]["Gradient boosting"]
kpi = pd.DataFrame([(1, "Human reviews on time", "95% or more"), (2, "Decision accuracy (estimated)", "95% or more"), (3, "Automatic removals that were right", "97% or more"), (4, "Overturned per 1,000 removals", "12 or fewer"),
                    (5, "Decided automatically", "Tracked only")], columns=["Order", "KPI", "Target"])
glossary = pd.DataFrame([
    ("Human reviews on time", "Human reviews decided inside their target, divided by all human reviews whose target has passed. Open cases past their target count as late.", "High severity 4 h, medium 12 h, low 24 h"),
    ("Decision accuracy", "Share of decisions a quality checker agreed with. Each check is weighted by how many decisions it stands for.", "People's decisions are checked more often than the model's"),
    ("Precision", "Of the automatic removals that were checked, the share that were right.", "Read it with its margin when checks are few"),
    ("Overturned per 1,000", "Removals reversed on appeal within 14 days, per 1,000 removals.", "Leaves out the last 14 days"),
    ("Decided automatically", "Cases the model removed or kept without a person, divided by all cases.", "Not a quality measure"),
    ("Close to target", "The scorecard missed its target, but by less than the likely error from checking only a sample.", "A real miss is still possible"),
    ("Open cases", "Human review cases created but not yet decided at the end of the day.", "Taken at midnight, Dublin time"),
    ("Load", "Human reviews that arrived, divided by the reviews the team on shift could complete.", "Above 100% means the queue grows")], columns=["Metric", "Definition", "Watch out for"])

TABLES = {
    "Cases": (cases, {"Day": DT, "Language": S, "Policy": S, "Surface": S, "Route": S, **{k: D for k in num}}),
    "Dates": (dates, {"Day": DT, "Week": DT, "Model Version": S, "Month": S, "Month Order": I}),
    "Languages": (pd.DataFrame({"Language": sorted(cases.Language.unique())}), {"Language": S}), "Policies": (pd.DataFrame({"Policy": sorted(cases.Policy.unique())}), {"Policy": S}),
    "Queue": (queue, {"Day": DT, "Language": S, "Capacity": D, "Open Cases": D}), "Drivers": (drivers, {"Group": S, "Added": D, "Rank": I}), "Release": (release, {"Version": S, "Two": D, "Rest": D}),
    "Themes": (themes, {"Theme": S, "Problem": D, "Rest": D}), "Alerts": (alerts, {"First Seen": DT, "Alert": S, "Where": S, "Seen": S, "Usual": S, "Days Flagged": I, "Cause": S}),
    "Gains": (gains, {"Checked": I, "Found": D, "Random": D}), "Thresholds": (thr, {"Policy": S, "Cut": I, "Precision": D, "Caught": D, "People": D}),
    "Data Checks": (dq, {"No": I, "Check": S, "Rows Found": I, "What was done": S}), "Scorecard": (kpi, {"Order": I, "KPI": S, "Target": S}), "Glossary": (glossary, {"Metric": S, "Definition": S, "Watch out for": S})}
HIDDEN = {("Cases", c) for c in ["Day", "Language", "Policy", *num]} | {("Data Checks", "No"), ("Dates", "Month Order"), ("Queue", "Day"), ("Queue", "Language"), ("Queue", "Capacity"), ("Queue", "Open Cases"), ("Scorecard", "Order"), ("Drivers", "Rank")}
KEYS = {("Dates", "Day"), ("Languages", "Language"), ("Policies", "Policy")}
SORT = {("Data Checks", "Check"): "No", ("Dates", "Month"): "Month Order", ("Scorecard", "KPI"): "Order"}
REL = [("Cases", "Day", "Dates", "Day"), ("Cases", "Language", "Languages", "Language"), ("Cases", "Policy", "Policies", "Policy"), ("Queue", "Day", "Dates", "Day"), ("Queue", "Language", "Languages", "Language")]

sw = lambda f: "SWITCH ( SELECTEDVALUE ( Scorecard[Order] ), " + ", ".join(f"{i}, {f(m, i)}" for i, m in enumerate(["[On-time %]", "[Accuracy %]", "[Removal Precision %]", "[Overturned per 1,000]", "[Automation %]"], 1)) + " )"
NOW, OLD = "Dates[Week] >= DATE ( 2026, 11, 2 )", "Dates[Week] >= DATE ( 2026, 10, 5 ), Dates[Week] <= DATE ( 2026, 10, 26 )"
NOW4, OLD4 = "Dates[Week] >= DATE ( 2026, 10, 19 ), Dates[Week] <= DATE ( 2026, 11, 9 )", "Dates[Week] >= DATE ( 2026, 9, 21 ), Dates[Week] <= DATE ( 2026, 10, 12 )"
per = lambda a, b_: lambda m, i: f'FORMAT ( CALCULATE ( {m}, {b_ if i == 4 else a} ), "{"0.0" if i == 4 else "0.0%"}" )'
cur = lambda m, i: f"CALCULATE ( {m}, {NOW4 if i == 4 else NOW} )"
goal, near = {1: ">= 0.95", 2: ">= 0.95", 3: ">= 0.97", 4: "<= 12"}, {1: ">= 0.94", 2: ">= 0.94", 3: ">= 0.958", 4: "<= 13.5"}   # near: the miss is within the margin of the sample
part = lambda lang: f'CALCULATE ( SUM ( Queue[Open Cases] ), KEEPFILTERS ( Languages[Language] = "{lang}" ) )'
MEASURES = [
    ("Total Cases", "SUM ( Cases[Case Count] )", "#,0"), ("Removals", "SUM ( Cases[Removed] )", "#,0"), ("Human Reviews", 'CALCULATE ( [Total Cases], KEEPFILTERS ( Cases[Route] = "Human review" ) )', "#,0"),
    ("Automation %", "1 - DIVIDE ( [Human Reviews], [Total Cases] )", "0.0%"), ("On-time %", "DIVIDE ( SUM ( Cases[On Time] ), SUM ( Cases[Timed] ) )", "0.0%"), ("Late Reviews", "SUM ( Cases[Timed] ) - SUM ( Cases[On Time] )", "#,0"),
    ("Accuracy %", "DIVIDE ( SUM ( Cases[Weight Correct] ), SUM ( Cases[Weight] ) )", "0.0%"), ("Quality Checks", "SUM ( Cases[Checks] )", "#,0"),
    ("Removal Precision %", 'CALCULATE ( DIVIDE ( SUM ( Cases[Correct] ), SUM ( Cases[Checks] ) ), KEEPFILTERS ( Cases[Route] = "Auto remove" ) )', "0.0%"),
    ("Reviewer Accuracy %", 'CALCULATE ( DIVIDE ( SUM ( Cases[Correct] ), SUM ( Cases[Checks] ) ), KEEPFILTERS ( Cases[Route] = "Human review" ) )', "0.0%"),
    ("Overturned per 1,000", "1000 * DIVIDE ( SUM ( Cases[Settled Overturned] ), SUM ( Cases[Settled Removed] ) )", "0.0"),
    ("Italian", part("Italian"), "#,0"), ("Spanish", part("Spanish"), "#,0"), ("Other languages", 'CALCULATE ( SUM ( Queue[Open Cases] ), KEEPFILTERS ( NOT Languages[Language] IN { "Italian", "Spanish" } ) )', "#,0"),
    ("Arrived", "[Human Reviews]", "#,0"), ("Capacity", "SUM ( Queue[Capacity] )", "#,0"), ("Load %", "DIVIDE ( [Arrived], [Capacity] )", "0%"),
    ("Added Overturns", "SUM ( Drivers[Added] )", "0.0"), ("German and Polish", "SUM ( Release[Two] ) / 100", "0%"), ("Other six languages", "SUM ( Release[Rest] ) / 100", "0%"),
    ("Affected group", "SUM ( Themes[Problem] ) / 100", "0%"), ("All other appeals", "SUM ( Themes[Rest] ) / 100", "0%"),
    ("Scam Cases", 'CALCULATE ( [Total Cases], Languages[Language] = "Spanish", Policies[Policy] = "Scams and fraud", Cases[Surface] = "LIVE" )', "#,0"),
    ("Alerts Raised", "COUNTROWS ( Alerts )", "0"), ("Alerts With a Cause", 'CALCULATE ( [Alerts Raised], KEEPFILTERS ( Alerts[Cause] <> "Nothing found" ) )', "0"),
    ("Riskiest first", "SUM ( Gains[Found] ) / 100", "0%"), ("Picked at random", "SUM ( Gains[Random] ) / 100", "0%"),
    ("Violations removed", "AVERAGE ( Thresholds[Caught] ) / 100", "0%"), ("Sent to people", "AVERAGE ( Thresholds[People] ) / 100", "0%"), ("Precision", "AVERAGE ( Thresholds[Precision] ) / 100", "0.0%"),
    ("Last 4 Weeks", sw(per(NOW, NOW4)), "TEXT"), ("4 Before That", sw(per(OLD, OLD4)), "TEXT"),
    ("Status", "SWITCH ( SELECTEDVALUE ( Scorecard[Order] ), " + ", ".join(f'{i}, IF ( {cur(m, i)} {goal[i]}, "On target", IF ( {cur(m, i)} {near[i]}, "Close", "Off target" ) )' for i, m in enumerate(["[On-time %]", "[Accuracy %]", "[Removal Precision %]", "[Overturned per 1,000]"], 1)) + ', 5, "Tracked" )', "TEXT"),
    ("Status Colour", 'SWITCH ( [Status], "Off target", "#fe2c55", "On target", "#25f4ee", "Close", "#ffffff", "#a8a8b0" )', None),
    ("On-time Colour", 'IF ( [On-time %] < 0.95, "#fe2c55", "#25f4ee" )', None), ("Version Colour", 'IF ( SELECTEDVALUE ( Dates[Model Version] ) = "v4.1", "#fe2c55", "#6e6e78" )', None),
    ("Driver Colour", 'IF ( MAX ( Drivers[Rank] ) <= 2, "#fe2c55", "#6e6e78" )', None), ("Cause Colour", 'IF ( SELECTEDVALUE ( Alerts[Cause] ) = "Nothing found", "#a8a8b0", "#25f4ee" )', None),
    ("Heat Colour", 'SWITCH ( TRUE (), ISBLANK ( [Overturned per 1,000] ), "#1c1c20", [Overturned per 1,000] >= 30, "#fe2c55", [Overturned per 1,000] >= 20, "#a32440", [Overturned per 1,000] >= 14, "#5c2030", "#26262b" )', None)]

put(PB / f"{NAME}.pbip", {"$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})
put(SM / "definition.pbism", {"version": "4.2", "settings": {}})
put(SM / "definition/database.tmdl", "database\n\tcompatibilityLevel: 1567\n")
put(SM / "definition/model.tmdl", "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-IE\n\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
    "annotation __PBI_TimeIntelligenceEnabled = 0\n\n" + "".join(f"ref table {q(k)}\n" for k in [*TABLES, "Key Measures"]))
put(SM / "definition/relationships.tmdl", "".join(f"relationship {a.lower()}_{c.lower()}\n\tfromColumn: {q(a)}.{q(b1)}\n\ttoColumn: {q(c)}.{q(d)}\n\n" for a, b1, c, d in REL))
for name, (df, types) in TABLES.items():
    s = f"table {q(name)}\n\n"
    for c, ty in types.items():
        s += f"\tcolumn {q(c)}\n\t\tdataType: {ty}\n" + ("\t\tisHidden\n" if (name, c) in HIDDEN else "") + ("\t\tisKey\n" if (name, c) in KEYS else "") + ("\t\tformatString: d mmm\n" if ty == DT else "")
        s += f"\t\tsummarizeBy: none\n\t\tsourceColumn: {c}\n" + (f"\t\tsortByColumn: {q(SORT[name, c])}\n" if (name, c) in SORT else "") + "\n"
    put(SM / f"definition/tables/{name}.tmdl", s + f"\tpartition {q(name)} = m\n\t\tmode: import\n\t\tsource =\n" + "".join("\t\t\t\t" + l + "\n" for l in m_source(df, types)))
s = "table 'Key Measures'\n\n"
for k, dax, f in MEASURES:
    dax = re.sub(r"\b(" + "|".join(t for t in TABLES if " " not in t) + r")(?=\[| \))", r"'\1'", dax)       # quote table names: Cases is a reserved word
    s += f"\tmeasure {q(k)} = {dax}\n" + ("\t\tisHidden\n" if f is None else "" if f == "TEXT" else f"\t\tformatString: {f}\n") + "\n"
put(SM / "definition/tables/Key Measures.tmdl", s + "\tcolumn Placeholder\n\t\tdataType: string\n\t\tisHidden\n\t\tsummarizeBy: none\n\t\tsourceColumn: Placeholder\n\n\tpartition 'Key Measures' = m\n\t\tmode: import\n\t\tsource =\n\t\t\t\tlet\n\t\t\t\t    Source = #table(type table [Placeholder = text], {})\n\t\t\t\tin\n\t\t\t\t    Source\n")

# ---------- pages ----------
PAGES = [("overview", "Overview"), ("quality", "Decision quality"), ("queues", "Review queues"), ("overturns", "Why overturns rose"), ("alerts", "Early warnings"), ("checks", "Smarter checking"), ("metrics", "Metrics and data")]
SHORT.update({"Last 4 Weeks": "Last 4 wks", "4 Before That": "4 wks before", "Total Cases": "Cases", "Overturned per 1,000": "Overturned per 1,000", "Reviewer Accuracy %": "Reviewers", "Removal Precision %": "Auto removals", "On-time %": "On time", "Late Reviews": "Late", "Load %": "Load"})
DAY, WEEK, LANG, POL, VER = ("Dates", "Day"), ("Dates", "Week"), ("Languages", "Language"), ("Policies", "Policy"), ("Dates", "Model Version")


def shell(pid, name, head, sub, slicers=()):
    p = Page(pid, name)
    box = lambda c: {"shape": [{"properties": {"tileShape": st("rectangle")}}], "fill": [{"properties": {"show": b(True)}}, {"properties": {"fillColor": col(c), "transparency": n(0)}, "selector": {"id": "default"}}], "outline": [{"properties": {"show": b(False)}}]}
    p.add("shape", 0, 0, 192, 720, objects=box(RAIL)); p.add("shape", 0, 0, 96, 5, objects=box(CYAN)); p.add("shape", 96, 0, 96, 5, objects=box(RED))
    p.text(12, 24, 176, 84, [[("Safety operations", 15, INK, True)], [("1 June to 29 November 2026", 9, MUTED, False)]])
    for i, (tid, tn) in enumerate(PAGES):
        on = tid == pid; cont = container(card=False)
        cont["visualLink"] = [{"properties": {"show": b(True), "type": st("PageNavigation"), "navigationSection": st(tid)}}]
        p.add("actionButton", 12, 112 + i * 46, 168, 38, objects={"icon": [{"properties": {"show": b(False)}}], "outline": [{"properties": {"show": b(False)}}],
            "text": [{"properties": {"show": b(True)}}, {"properties": {"text": st(tn), "fontSize": n(10.5), "bold": b(on), "fontColor": col("#000000" if on else "#e4e4e8"), "fontFamily": st("Segoe UI"), "horizontalAlignment": st("left"), "leftMargin": n(12)}, "selector": {"id": "default"}}],
            "fill": [{"properties": {"show": b(True)}}, {"properties": {"fillColor": col(CYAN if on else RAIL), "transparency": n(0)}, "selector": {"id": "default"}}],
            "shape": [{"properties": {"tileShape": st("rectangleRounded"), "roundEdge": n(8)}}]}, cont=cont)
    p.text(12, 632, 172, 76, [[("Simulated data. An independent project, not made by or for TikTok.", 8.5, MUTED, False)]])
    p.text(L - 8, 8, W - 208 * len(slicers), 72, [[(head, 16, INK, True)], [(sub, 10.5, MUTED, False)]])
    for j, (f_, lab) in enumerate(slicers):
        p.add("slicer", L + W - 208 * (len(slicers) - j) + 8, 12, 200, 60, {"Values": [f_]}, {"data": [{"properties": {"mode": st("Dropdown")}}], "selection": [{"properties": {"singleSelect": b(False), "selectAllCheckboxEnabled": b(True)}}],
            "header": [{"properties": {"show": b(True), "text": st(lab), "fontColor": col(MUTED), "textSize": n(9)}}], "items": [{"properties": {"fontColor": col(INK), "textSize": n(10)}}]}, extra={"syncGroup": {"groupName": lab, "fieldChanges": True, "filterChanges": True}})
    return p


def paint(p, column, measure, what="fontColor"):
    """Colour one column of the table just added, using a colour measure."""
    p.v[-1]["visual"]["objects"]["values"].append({"properties": {what: {"solid": {"color": {"expr": fld(M(measure))}}}}, "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"Key Measures.{column}" if isinstance(column, str) else ".".join(column)}})


def baseline(p, start, end=None):
    """Percentages near the top need a shorter axis to show any difference."""
    for o in p.v[-1]["visual"]["objects"]["valueAxis"]:
        o["properties"].update({"start": n(start), **({"end": n(end)} if end else {})})


def lines(p, width=3):
    p.v[-1]["visual"]["objects"]["lineStyles"] = [{"properties": {"strokeWidth": n(width), "showMarker": b(False)}}]


BY = [(LANG, "Language"), (POL, "Policy")]
h, inc, dr, inv = res("11_headline").iloc[0], res("22_incident_cost").set_index("language"), res("14_overturn_drivers"), res("15_release_check").set_index(["model_version", "language_group"])
theme, ha = th.set_index("note_theme"), res("20_human_accuracy").set_index("policy")
two = dr[dr.policy.eq("Harassment and bullying") & dr.language.isin(["German", "Polish"])]
es = res("17_demand_and_capacity").query("language == 'Spanish' and week_start < '2026-11-02'")
spare, left = es.capacity.mean() - es.arrived.tail(8).mean(), queue[(queue.Language == "Spanish")].sort_values("Day")["Open Cases"].iloc[-1]
total = two.share_of_rise_pct.sum()
SHARE = "German and Polish harassment explain the whole rise in overturns. Everything else together fell slightly." if total > 100 else f"German and Polish harassment made up {total:.0f}% of the rise in overturns."
load = cases[cases.Route == "Human review"].groupby("Language")["Case Count"].sum() / queue.groupby("Language").Capacity.sum()
peak = queue.groupby("Language")["Open Cases"].max()
real = al[al.incident != ""].groupby("incident").days_to_detect.min(); sept = al[al.first_alert >= "2026-09-01"]
cut = thr[thr.Policy == "All policies"].set_index("Cut")

p1 = shell("overview", "Overview", "Quality is near target, but reviews slowed in November", "Two review teams fell behind, one after a staff shortage and one after a scam wave", BY)
kpis(p1, [("Total Cases", "Cases", INK), ("Automation %", "Decided automatically", INK), ("On-time %", "Reviews on time", RED), ("Accuracy %", "Accuracy (estimated)", CYAN), ("Overturned per 1,000", "Overturns per 1,000", INK)])
p1.add("lineChart", L, 192, 624, 252, {"Category": [WEEK], "Y": [M("On-time %")]}, axes(val=True, labels=False, colour=CYAN), container("Human reviews finished on time", "Percent, by week"), (WEEK, "Ascending")); lines(p1); baseline(p1, .6, 1)
table(p1, L, 456, 624, 248, [("Scorecard", "KPI"), ("Scorecard", "Target"), M("Last 4 Weeks"), M("4 Before That"), M("Status")], [236, 92, 86, 100, 74], "Scorecard", "The overturned line uses the four weeks to 15 November, because appeals take up to 14 days", (("Scorecard", "KPI"), "Ascending"), totals=False)
paint(p1, "Status", "Status Colour")
note(p1, L + 636, 192, 420, 512, "Three things that need a decision", [
    f"1. Spanish reviews need extra cover now. A scam wave on LIVE pushed the queue to {peak.Spanish:.0f} cases, and only {inc.on_time_pct.Spanish:.0f}% were on time from 2 November. The wave ended on 15 November but the queue has barely moved.",
    f"2. Plan the catch-up, not just the return. Italian reviews got their full team back on 26 October, yet {inc.missed_after_cause_ended.Italian:.0f} of {inc.missed.Italian:.0f} late reviews came after that date.",
    f"3. Test model releases by language. Version 4.1 wrongly removed harmless posts. {SHARE}",
    "Accuracy stayed close to 95% in November, so there is no sign yet that slow queues led to worse decisions."])

p2 = shell("quality", "Decision quality", f"About {h.accuracy_pct:.0f} in 100 decisions are right", f"Estimated from {h.checks:,.0f} quality checks, weighted to represent every decision", BY)
p2.add("clusteredBarChart", L, 88, 522, 300, {"Category": [POL], "Y": [M("Reviewer Accuracy %")]}, axes(colour=CYAN), container("Accuracy of human reviews, by policy", "Percent of checked decisions that were right"), (M("Reviewer Accuracy %"), "Ascending"), [exclude(POL, "Unknown")]); baseline(p2, 0, 1.15)
p2.add("clusteredColumnChart", L + 534, 88, 522, 300, {"Category": [WEEK], "Y": [M("Overturned per 1,000")]}, axes(val=True, labels=False, by="Version Colour"), container("Overturned per 1,000 removals, by week", "Red bars are the weeks when model version 4.1 was live"), (WEEK, "Ascending"))
p2.add("pivotTable", L, 400, 696, 304, {"Rows": [POL], "Columns": [LANG], "Values": [M("Overturned per 1,000")]}, {"grid": [{"properties": {"gridVertical": b(False), "gridHorizontalColor": col(GRID), "rowPadding": n(3)}}],
    "columnHeaders": [{"properties": {"fontColor": col(MUTED), "fontSize": n(9.5), "backColor": col(CARD)}}], "rowHeaders": [{"properties": {"fontColor": col(INK), "fontSize": n(9.5), "backColor": col(CARD)}}],
    "values": [{"properties": {"fontSize": n(9.5), "fontColorPrimary": col(INK), "fontColorSecondary": col(INK), "backColorPrimary": col(CARD), "backColorSecondary": col(CARD)}}],
    "subTotals": [{"properties": {"rowSubtotals": b(False), "columnSubtotals": b(False)}}]}, container("Overturned per 1,000 removals, by policy and language", "Brighter red means more removals were reversed on appeal"), None, [exclude(POL, "Unknown")])
paint(p2, "Overturned per 1,000", "Heat Colour", "backColor")
note(p2, L + 708, 400, 348, 304, "What stands out", [
    f"Harassment and hate speech are the hardest calls for people, at {ha.accuracy_pct['Harassment and bullying']:.0f}% and {ha.accuracy_pct['Hate speech']:.0f}%. Context matters most there, so start refresher training with those two.",
    f"For harassment, reviewers miss more violations ({ha.missed['Harassment and bullying']:.0f}) than they wrongly remove ({ha.wrongly_removed['Harassment and bullying']:.0f}).",
    "German and Polish harassment stand out in the grid. The next pages explain why."])

p3 = shell("queues", "Review queues", "Teams run near full capacity, so queues clear slowly", "A short shock turns into weeks of late reviews", [BY[0]])
p3.add("lineChart", L, 88, 684, 288, {"Category": [DAY], "Y": [M("Spanish"), M("Italian"), M("Other languages")]}, series({"Spanish": RED, "Italian": CYAN, "Other languages": GREY}, val=True, labels=False), container("Open human review cases at the end of each day"), (DAY, "Ascending")); lines(p3)
p3.add("clusteredBarChart", L + 696, 88, 360, 288, {"Category": [LANG], "Y": [M("On-time %")]}, axes(by="On-time Colour"), container("Reviews on time, by language", "Red is below the 95% target"), (M("On-time %"), "Descending")); baseline(p3, 0, 1.2)
table(p3, L, 388, 684, 316, [LANG] + [M(k) for k in ("Arrived", "Capacity", "Load %", "On-time %", "Late Reviews")], [140, 100, 100, 90, 100, 100], "Work arriving against team capacity", "Load is work divided by capacity over the whole period", (M("Late Reviews"), "Descending"), totals=False)
note(p3, L + 696, 388, 360, 316, "What to do with this", [
    f"At {load.min():.0%} to {load.max():.0%} load, a team has little room to recover from even one bad week.",
    f"Spanish has room for only about {spare:.0f} extra reviews a week and {left:.0f} cases are open. On its own the queue would take around {left / spare:.0f} weeks to clear.",
    "Agree a trigger for cover: when a queue passes one day of capacity, bring in trained reviewers from a team with room.",
    "Work high severity cases first while a queue is long."])

p4 = shell("overturns", "Why overturns rose", "A model release removed harmless posts in German and Polish", "Overturned removals rose after version 4.1 went live on 14 September")
p4.add("clusteredBarChart", L, 88, 560, 300, {"Category": [("Drivers", "Group")], "Y": [M("Added Overturns")]}, axes(by="Driver Colour"), container("What drove the rise", "Extra overturned cases per 1,000 removals, five weeks before against five weeks after"), (M("Added Overturns"), "Descending"))
p4.add("clusteredColumnChart", L + 572, 88, 484, 300, {"Category": [("Release", "Version")], "Y": [M("German and Polish"), M("Other six languages")]}, series({"German and Polish": RED, "Other six languages": GREY}), container("Automatic harassment removals that were right", "Percent of checked cases, by model version"), (("Release", "Version"), "Ascending"))
p4.add("clusteredBarChart", L, 400, 560, 304, {"Category": [("Themes", "Theme")], "Y": [M("Affected group"), M("All other appeals")]}, series({"Affected group": RED, "All other appeals": GREY}), container("What creators said when they won their appeal", "Percent of overturned appeals, grouped from the comment"), (M("Affected group"), "Descending"))
note(p4, L + 572, 400, 484, 304, "What happened and what to change", [
    f"The numbers show where. {SHARE}",
    f"The comments suggest why. {theme.problem_pct['Joking with friends'] + .001:.0f}% of the affected creators said they were joking with friends, against {theme.everyone_else_pct['Joking with friends'] + .001:.0f}% elsewhere.",
    f"Checks agree. Precision fell to {inv.precision_pct['v4.1', 'German and Polish']:.0f}% in version 4.1 and recovered in 4.2. That rests on only {inv.checks['v4.1', 'German and Polish']:.0f} checks, so read it with the appeals.",
    "Change: check at least 100 automatic removals per language and policy before a full release, and review the removals nobody appealed."])

p5 = shell("alerts", "Early warnings", f"The alerts caught all three problems within {real.max():.0f} days", "Each alert uses only what was known on that day")
p5.add("clusteredColumnChart", L, 88, 684, 268, {"Category": [DAY], "Y": [M("Scam Cases")]}, axes(val=True, labels=False, colour=RED), container("Scam and fraud cases on Spanish LIVE, by day", "The alert fired on 2 November, the first day of the wave"), (DAY, "Ascending"))
note(p5, L + 696, 88, 360, 268, "How well it works", [
    f"From September, {len(sept)} alerts were raised and {(sept.incident != '').sum()} pointed to a real problem.",
    f"Days to detect: scam wave {real['3 Scam wave']:.0f}, staff shortage {real['2 Staff shortage']:.0f}, model release {real['1 Model release']:.0f}.",
    "Polish harassment was too small to trigger its own alert. The investigation found it, not the alert."])
table(p5, L, 368, W, 336, [("Alerts", c) for c in ("First Seen", "Alert", "Where", "Seen", "Usual", "Days Flagged", "Cause")], [90, 140, 270, 120, 120, 110, 160], "Alert log", "Limits were set on the quiet weeks from June to August, then tested on September to November", (("Alerts", "First Seen"), "Ascending"), totals=False)
paint(p5, ("Alerts", "Cause"), "Cause Colour")

p6 = shell("checks", "Smarter checking", f"Checking the riskiest 10% of decisions finds {gb['errors_found_at_10pct']:.0%} of the errors", f"Today's sampling would find {met['errors_found_at_10pct_todays_sampling']:.0%} with the same effort. Tested on {met['test_checks']:,} checks after 28 September")
p6.add("lineChart", L, 88, 522, 340, {"Category": [("Gains", "Checked")], "Y": [M("Riskiest first"), M("Picked at random")]}, series({"Riskiest first": CYAN, "Picked at random": GREY}, val=True, labels=False), container("Errors found as more decisions are checked", "Bottom axis: percent of decisions checked"), (("Gains", "Checked"), "Ascending")); lines(p6)
only = exclude(("Thresholds", "Policy"), "All policies"); only["filter"]["Where"][0]["Condition"] = only["filter"]["Where"][0]["Condition"]["Not"]["Expression"]
p6.add("lineChart", L + 534, 88, 522, 340, {"Category": [("Thresholds", "Cut")], "Y": [M("Precision"), M("Violations removed"), M("Sent to people")]}, series({"Precision": INK, "Violations removed": CYAN, "Sent to people": RED}, val=True, labels=False), container("What happens if the automatic removal limit changes", "Bottom axis: model score needed to remove without a person"), (("Thresholds", "Cut"), "Ascending"), [only]); lines(p6)
note(p6, L, 440, 522, 264, "Use the model to choose what to check", [
    "It ranks decisions by the chance that they are wrong. Checkers look at the top of the list first.",
    "Keep a random sample alongside it. Without one, the accuracy figure on the first page would no longer be fair.",
    f"It ranks a wrong decision above a right one {gb['auc']:.0%} of the time, so it is a guide and not a verdict."])
note(p6, L + 534, 440, 522, 264, "A stricter limit would not fix quality", [
    f"Raising the limit from 80 to 90 sends {cut.People[90]:.0f}% of cases to people instead of {cut.People[80]:.0f}%, but precision only moves from {cut.Precision[80]:.1f}% to {cut.Precision[90]:.1f}%.",
    "Wrong removals score as high as right ones, so the score cannot separate them. Better training examples would help more than a stricter limit.",
    "With queues already long, this is not the time to send more cases to people."])

p7 = shell("metrics", "Metrics and data", "Every number has one definition and passes the same checks", "The report stops building if a check that must be zero finds anything")
table(p7, L, 76, W, 346, [("Glossary", c) for c in ("Metric", "Definition", "Watch out for")], [176, 520, 300], "What each metric means", None, (("Glossary", "Metric"), "Ascending"), totals=False)
p7.v[-1]["visual"]["objects"]["values"][0]["properties"]["wordWrap"] = b(True)
table(p7, L, 430, W, 282, [("Data Checks", c) for c in ("Check", "Rows Found", "What was done")], [400, 130, 480], "Data checks", None, (("Data Checks", "Check"), "Ascending"), totals=False)

put(RP / "definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
put(RP / "definition/version.json", {"$schema": SCH + "versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
put(RP / "StaticResources/RegisteredResources/SafetyTheme.json", {"name": "SafetyTheme", "dataColors": [CYAN, RED, "#ffffff", "#8a8a94", "#7fdad7", "#ff8aa1", "#c4c4cc", GREY], "background": CARD, "foreground": INK, "tableAccent": CYAN})
put(RP / "definition/report.json", {"$schema": SCH + "report/1.0.0/schema.json", "layoutOptimization": "None", "themeCollection": {"customTheme": {"name": "SafetyTheme.json", "reportVersionAtImport": "5.60", "type": "RegisteredResources"}},
    "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "SafetyTheme.json", "path": "SafetyTheme.json", "type": "CustomTheme"}]}],
    "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized", "defaultDrillFilterOtherVisuals": True, "useEnhancedTooltips": True}})
P = [p1, p2, p3, p4, p5, p6, p7]
put(RP / "definition/pages/pages.json", {"$schema": SCH + "pagesMetadata/1.0.0/schema.json", "pageOrder": [p.id for p in P], "activePageName": "overview"})
for p in P:
    put(RP / f"definition/pages/{p.id}/page.json", {"$schema": SCH + "page/1.0.0/schema.json", "name": p.id, "displayName": p.name, "displayOption": "FitToPage", "height": 720, "width": 1280,
        "objects": {"background": [{"properties": {"color": col(CANVAS), "transparency": n(0)}}]}})
    for v in p.v: put(RP / f"definition/pages/{p.id}/visuals/{v['name']}/visual.json", v)
print(sum(len(p.v) for p in P), "visuals on", len(P), "pages;", len(cases), "case rows")
for p in P:
    print("\n##", p.name)
    for v in p.v:
        if v["visual"]["visualType"] == "textbox" and v["position"]["x"] >= 200:
            print("\n".join("  " + r["value"] for x in v["visual"]["objects"]["general"][0]["properties"]["paragraphs"] for r in x["textRuns"] if r["value"].strip()))
