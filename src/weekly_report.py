"""Write the weekly Excel pack. Run with a week start date, or with nothing for the latest full week."""
import sys
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.properties import PageSetupProperties
from openpyxl.utils import get_column_letter
from config import DATA, ROOT, engine

db = engine()
wk = pd.read_sql("SELECT * FROM v_weekly_kpi ORDER BY week_start", db, parse_dates=["week_start"])
wk.iloc[:, 2:] = wk.iloc[:, 2:].astype(float)
week = pd.Timestamp(sys.argv[1]) if len(sys.argv) > 1 else wk.week_start.max()
end = week + pd.Timedelta(6, "D")
hist = wk[wk.week_start <= week].tail(13).reset_index(drop=True)
lang = pd.read_sql(f"""SELECT language AS `Language`, COUNT(*) AS `Human reviews`, SUM(within_sla = 0) AS `Late`, NULL AS `On time`, SUM(decided_at IS NULL) AS `Not yet decided`
  FROM v_case WHERE route = 'Human review' AND week_start = '{week.date()}' GROUP BY language ORDER BY `Late` DESC""", db)
pol = pd.read_sql(f"""SELECT policy AS `Policy`, COUNT(*) AS `Cases`, SUM(decision = 'Remove') AS `Removed`, NULL AS `Removal rate`, COUNT(weight) AS `Quality checks`, SUM(COALESCE(correct = 0, 0)) AS `Errors found`
  FROM v_case WHERE week_start = '{week.date()}' GROUP BY policy ORDER BY `Cases` DESC""", db)
al = pd.read_csv(DATA / "alerts.csv", parse_dates=["first_alert", "last_alert"])
al = al[(al.first_alert <= end) & (al.last_alert >= week)]

BLACK, RED, GREY = "000000", "D81E45", "666670"
wb = Workbook()


def sheet(name, title, sub):
    ws = wb.create_sheet(name)
    ws.sheet_view.showGridLines = False
    ws["A1"], ws["A2"] = title, sub
    ws["A1"].font, ws["A2"].font = Font(name="Arial", size=15, bold=True), Font(name="Arial", size=10, color=GREY)
    return ws


def grid(ws, row, df, formats=None, widths=None):
    for j, c in enumerate(df.columns, 1):
        x = ws.cell(row, j, c)
        x.font, x.fill, x.alignment = Font(name="Arial", size=10, bold=True, color="FFFFFF"), PatternFill("solid", fgColor=BLACK), Alignment(wrap_text=True, vertical="center", horizontal="left" if j == 1 else "right")
        ws.column_dimensions[get_column_letter(j)].width = (widths or {}).get(c, 16)
        for i, v in enumerate(df[c], row + 1):
            y = ws.cell(i, j, None if pd.isna(v) else v.to_pydatetime() if isinstance(v, pd.Timestamp) else float(v) if not isinstance(v, str) else v)
            y.font, y.number_format = Font(name="Arial", size=10), (formats or {}).get(c, "#,##0" if not isinstance(v, str) else "General")
            y.alignment = Alignment(horizontal="left" if j == 1 else "right")
    ws.freeze_panes = ws.cell(row + 1, 2)
    return row + len(df)


wb.remove(wb.active)
s = sheet("Summary", "Safety operations weekly report", f"Week of {week:%d %B %Y}. Simulated data, not TikTok figures.")
ROWS = [("Human reviews on time", "human_sla_pct", 95, 1), ("Decision accuracy (estimated)", "accuracy_pct", 95, 1), ("Automatic removals that were right", "auto_precision_pct", 97, 1), ("Overturned per 1,000 removals", "overturns_per_1000_removals", 12, -1), ("Decided automatically", "automation_pct", None, 0)]
n = len(hist)
cols = {c: get_column_letter(j) for j, c in enumerate(["week_start", "cases", "automation_pct", "human_sla_pct", "accuracy_pct", "auto_precision_pct", "overturns_per_1000_removals"], 1)}
tab = pd.DataFrame({"Measure": [r[0] for r in ROWS], "This week": None, "Last week": None, "Average of earlier weeks": None, "Target": [r[2] for r in ROWS], "Status": None})
grid(s, 4, tab, widths={"Measure": 38, "Status": 24})
last = 4 + n
for i, (_, c, goal, way) in enumerate(ROWS, 5):
    k, pct = cols[c], c != "overturns_per_1000_removals"
    for col, f in (("B", f"=IF(Trend!{k}{last}=\"\",\"Not settled\",Trend!{k}{last})"), ("C", f"=IF(Trend!{k}{last - 1}=\"\",\"Not settled\",Trend!{k}{last - 1})"), ("D", f"=AVERAGE(Trend!{k}5:{k}{last - 1})")):
        s[f"{col}{i}"] = f; s[f"{col}{i}"].number_format = "0.0%" if pct else "0.0"
    if goal:
        s[f"E{i}"] = goal / 100 if pct else goal; s[f"E{i}"].number_format = "0%" if pct else "0"
        s[f"F{i}"] = f'=IF(ISNUMBER(B{i}),IF(B{i}{">=" if way > 0 else "<="}E{i},"On target","Off target"),"Waiting for appeals")'
    else:
        s[f"E{i}"], s[f"F{i}"] = "None set", "Tracked"
    for col in "BCDEF": s[f"{col}{i}"].font, s[f"{col}{i}"].alignment = Font(name="Arial", size=10), Alignment(horizontal="right")
s.conditional_formatting.add("F5:F9", CellIsRule(operator="equal", formula=['"Off target"'], font=Font(color=RED, bold=True)))
worst = lang[lang.Late > 0].head(2)
lines = [f"{r.Language}: {r.Late:.0f} of {r['Human reviews']:.0f} human reviews were late." for _, r in worst.iterrows()]
lines += [f"Alert from {a.first_alert:%d %b}: {a.alert.lower()} in {a.group.replace(' / ', ', ')}." for _, a in al.iterrows()] or ["No alerts were open this week."]
s["A12"] = "What needs attention"; s["A12"].font = Font(name="Arial", size=12, bold=True)
for i, t in enumerate(lines, 13): s[f"A{i}"] = t; s[f"A{i}"].font = Font(name="Arial", size=10)
e = 14 + len(lines)
checks, p = pol["Quality checks"].sum(), hist.accuracy_pct.iloc[-1] / 100
for i, t in enumerate([f"This week has {checks:.0f} quality checks, so accuracy can move by about {196 * (p * (1 - p) / checks) ** .5:.0f} points by chance alone.", "Overturn rates appear once removals are 14 days old, because appeals are still arriving before then.", "Late includes cases still open past their target. Accuracy is estimated from weighted quality checks."], e):
    s[f"A{i}"] = t; s[f"A{i}"].font = Font(name="Arial", size=9, color=GREY)

t = sheet("Trend", "Last 13 weeks", "Each row is a week starting on Monday")
h = hist[list(cols)].copy(); h.iloc[:, 2:6] = h.iloc[:, 2:6] / 100
h.columns = ["Week", "Cases", "Decided automatically", "Reviews on time", "Accuracy", "Auto removals right", "Overturned per 1,000"]
grid(t, 4, h, {"Week": "d mmm yyyy", "Cases": "#,##0", "Overturned per 1,000": "0.0", **{c: "0.0%" for c in h.columns[2:6]}})
ch = LineChart(); ch.title, ch.height, ch.width, ch.legend = "Human reviews on time", 7.5, 20, None
ch.add_data(Reference(t, min_col=4, min_row=4, max_row=4 + n), titles_from_data=True); ch.set_categories(Reference(t, min_col=1, min_row=5, max_row=4 + n))
ch.y_axis.scaling.min, ch.y_axis.scaling.max = .5, 1
ch.series[0].graphicalProperties.line.solidFill, ch.series[0].smooth = RED, False
ch.y_axis.number_format, ch.x_axis.number_format, ch.y_axis.delete, ch.x_axis.delete = "0%", "d mmm", False, False
t.add_chart(ch, f"A{7 + n}")

l = sheet("Languages", "Human reviews by language", f"Week of {week:%d %B %Y}")
m = grid(l, 4, lang, {"On time": "0.0%"})
for i in range(5, m + 1): l[f"D{i}"] = f"=1-C{i}/B{i}"; l[f"D{i}"].number_format = "0.0%"
p = sheet("Policies", "Cases by policy", f"Week of {week:%d %B %Y}")
m = grid(p, 4, pol, {"Removal rate": "0.0%"}, {"Policy": 28})
for i in range(5, m + 1): p[f"D{i}"] = f"=C{i}/B{i}"; p[f"D{i}"].number_format = "0.0%"
for ws in wb: ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight, ws.sheet_properties.pageSetUpPr = "landscape", 1, 0, PageSetupProperties(fitToPage=True)
out = ROOT / f"reports/weekly_report_{week:%Y-%m-%d}.xlsx"
out.parent.mkdir(exist_ok=True); wb.save(out); print(out.name, lines)
