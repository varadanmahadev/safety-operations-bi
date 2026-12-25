"""Small helpers for writing Power BI project files: visuals, tables and page parts."""
import base64
import json
import zlib

I, D, S, DT = "int64", "double", "string", "dateTime"
L, W = 208, 1056  # left edge and width of the content area
q = lambda n: n if n.replace("_", "").isalnum() else f"'{n}'"


def put(p, s):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s if isinstance(s, str) else json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")


def m_source(df, types):
    out = df.copy()
    for c, ty in types.items():
        if ty == I:
            out[c] = out[c].astype("Int64")
    z = zlib.compressobj(9, zlib.DEFLATED, -15)
    b64 = base64.b64encode(z.compress(out.to_csv(index=False).encode()) + z.flush()).decode()
    conv = ", ".join('{"%s", %s}' % (c, {I: "Int64.Type", D: "type number", S: "type text", DT: "type date"}[ty]) for c, ty in types.items())
    return ["let", f'    Raw = Binary.Decompress(Binary.FromText("{b64}", BinaryEncoding.Base64), Compression.Deflate),',
            "    Rows = Table.PromoteHeaders(Csv.Document(Raw, [Delimiter = \",\", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]), [PromoteAllScalars = true]),",
            '    Blanks = Table.ReplaceValue(Rows, "", null, Replacer.ReplaceValue, Table.ColumnNames(Rows)),',
            f'    Typed = Table.TransformColumnTypes(Blanks, {{{conv}}}, "en-US")', "in", "    Typed"]


# report parts
INK, MUTED, CYAN, RED, GREY, GRID, CANVAS, RAIL, CARD = "#ffffff", "#a8a8b0", "#25f4ee", "#fe2c55", "#6e6e78", "#33333a", "#121214", "#000000", "#1c1c20"
lit = lambda v: {"expr": {"Literal": {"Value": v}}}
st = lambda v: lit(f"'{v}'"); b = lambda v: lit("true" if v else "false"); n = lambda v: lit(f"{v}D"); col = lambda h: {"solid": {"color": st(h)}}
SCH = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
def fld(x):
    t, p = x
    k = "Measure" if t == "Key Measures" else "Column"
    return {k: {"Expression": {"SourceRef": {"Entity": t}}, "Property": p}}
M = lambda p: ("Key Measures", p)
SHORT = {}


def proj(x):
    return {"field": fld(x), "queryRef": ".".join(x), "nativeQueryRef": x[1], **({"displayName": SHORT[x[1]]} if x[0] == "Key Measures" and x[1] in SHORT else {})}



def container(title=None, sub=None, card=True):
    o = {"title": [{"properties": {"show": b(bool(title)), **({"text": st(title.replace("'", "''")), "fontSize": n(12), "bold": b(True), "fontColor": col(INK), "fontFamily": st("Segoe UI")} if title else {})}}],
         "background": [{"properties": {"show": b(card), **({"color": col(CARD), "transparency": n(0)} if card else {})}}],
         "border": [{"properties": {"show": b(card), **({"color": col(GRID), "radius": n(10)} if card else {})}}],
         "dropShadow": [{"properties": {"show": b(False)}}], "visualHeader": [{"properties": {"show": b(False)}}]}
    if card: o["padding"] = [{"properties": {k: n(12) for k in ("top", "bottom", "left", "right")}}]
    if sub: o["subTitle"] = [{"properties": {"show": b(True), "text": st(sub.replace("'", "''")), "fontSize": n(9.5), "fontColor": col(MUTED), "fontFamily": st("Segoe UI")}}]
    return o
class Page:
    def __init__(s, pid, name): s.id, s.name, s.v = pid, name, []
    def add(s, kind, x, y, w, h, roles=None, objects=None, cont=None, sort=None, filters=None, extra=None):
        vis = {"visualType": kind}
        if roles:
            vis["query"] = {"queryState": {r: {"projections": [{**proj(f), **({"active": True} if r in ("Category", "Values") and kind != "tableEx" else {})} for f in fs]} for r, fs in roles.items()}}
            if sort: vis["query"]["sortDefinition"] = {"sort": [{"field": fld(sort[0]), "direction": sort[1]}], "isDefaultSort": False}
        vis["objects"] = objects or {}; vis["visualContainerObjects"] = cont or container(card=False); vis["drillFilterOtherVisuals"] = True; vis.update(extra or {})
        i = len(s.v); d = {"$schema": SCH + "visualContainer/2.0.0/schema.json", "name": f"{s.id}_v{i:02d}", "position": {"x": x, "y": y, "z": i * 1000, "height": h, "width": w, "tabOrder": i * 1000}, "visual": vis}
        if filters: d["filterConfig"] = {"filters": filters}
        s.v.append(d)
    def text(s, x, y, w, h, paras, card=False):
        P = [{"textRuns": [{"value": t, "textStyle": {"fontFamily": "Segoe UI", "fontSize": f"{z}pt", "color": c, **({"fontWeight": "bold"} if bold else {})}} for t, z, c, bold in runs]} for runs in paras]
        s.add("textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": P}}]}, cont=container(card=card))
def exclude(x, val, i=0):
    a = x[0][0].lower()
    return {"name": f"flt_{x[1].replace(' ', '')}{i}", "field": fld(x), "type": "Categorical", "filter": {"Version": 2, "From": [{"Name": a, "Entity": x[0], "Type": 0}],
        "Where": [{"Condition": {"Not": {"Expression": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": a}}, "Property": x[1]}}], "Values": [[{"Literal": {"Value": "null" if val is None else f"'{val}'"}}]]}}}}}]}, "howCreated": "User"}
def axes(cat=True, val=False, labels=True, fmt=None, colour=None, by=None, fs=10):
    o = {"categoryAxis": [{"properties": {"show": b(cat), "showAxisTitle": b(False), "fontSize": n(fs), "labelColor": col(MUTED), "gridlineShow": b(False), "maxMarginFactor": lit("45L")}}],
         "valueAxis": [{"properties": {"show": b(val), "showAxisTitle": b(False), "fontSize": n(9), "labelColor": col(MUTED), "gridlineShow": b(val), "gridlineColor": col(GRID)}}],
         "labels": [{"properties": {"show": b(labels), "labelPosition": st("OutsideEnd"), "fontSize": n(10), "color": col(INK)}}], "legend": [{"properties": {"show": b(False)}}]}
    if by: o["dataPoint"] = [{"properties": {"fill": {"solid": {"color": {"expr": fld(M(by))}}}}, "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}]
    elif colour: o["dataPoint"] = [{"properties": {"fill": col(colour)}}]
    return o
def series(cols, legend=True, **k):
    o = axes(**k); o["dataPoint"] = [{"properties": {"fill": col(c)}, "selector": {"metadata": f"Key Measures.{m}"}} for m, c in cols.items()]
    o["legend"] = [{"properties": {"show": b(legend), "position": st("Top"), "fontSize": n(10), "labelColor": col(MUTED), "showTitle": b(False)}}]; return o


def kpis(p, items, y=88, h=92):
    w = (W - 12 * (len(items) - 1)) / len(items)
    for i, (m, lab, c) in enumerate(items):
        p.add("card", L + i * (w + 12), y, w, h, {"Values": [M(m)]}, {"labels": [{"properties": {"fontSize": n(25), "color": col(c), "fontFamily": st("Segoe UI Semibold"), "labelDisplayUnits": n(1)}}], "categoryLabels": [{"properties": {"show": b(False)}}]}, container(lab))


def note(p, x, y, w, h, title, lines):
    paras = [[(title, 12, INK, True)]]
    for l in lines: paras += [[(" ", 4, INK, False)], [(l, 10.5, "#d6d6dc", False)]]
    p.text(x, y, w, h, paras, card=True)


def table(p, x, y, w, h, fields, widths, title, sub, sort, filters=None, totals=True):
    p.add("tableEx", x, y, w, h, {"Values": fields}, {"grid": [{"properties": {"gridVertical": b(False), "gridHorizontalColor": col(GRID), "rowPadding": n(3)}}],
        "columnHeaders": [{"properties": {"fontColor": col(MUTED), "bold": b(True), "fontSize": n(10), "backColor": col(CARD)}}],
        "values": [{"properties": {"fontSize": n(10), "fontColorPrimary": col(INK), "fontColorSecondary": col(INK), "backColorPrimary": col(CARD), "backColorSecondary": col("#232328")}}], "total": [{"properties": {"totals": b(totals)}}],
        "columnWidth": [{"properties": {"value": n(k)}, "selector": {"metadata": ".".join(c)}} for c, k in zip(fields, widths)]}, container(title, sub), sort, filters)
