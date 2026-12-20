"""Plotly figures with one consistent, validated visual language.

Palette: planned/actual use a CVD-validated categorical pair (blue / orange); variance and
criticality use reserved status colours and always carry a text label, so colour is never
the only cue. One y-scale per chart (no dual axes).
"""
from __future__ import annotations

import re
import textwrap

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots

# ---- palette ---------------------------------------------------------------------------
PLANNED, ACTUAL = "#257DE0", "#F47230"
INK, MUTE, GRID, AXIS = "#1B2430", "#65708A", "#EEF2F7", "#C9D2DE"
GOOD, WARN, SERIOUS, BAD, NEUTRAL = "#0AAC23", "#F2A600", "#F18A59", "#DC3C3D", "#A0A7B4"
STATUS_COLORS = {"Completed": GOOD, "In Progress": PLANNED, "Not Started": NEUTRAL}
RAG_COLORS = {"Behind": BAD, "Watch": WARN, "On Track": GOOD, "Ahead": GOOD, "Complete": GOOD, "n/a": NEUTRAL}
CRIT_COLORS = {"Critical": BAD, "Near-critical": SERIOUS, "Non-critical": "#84B9F3", "Float unknown": NEUTRAL, "Completed": GOOD}
FONT = "Inter, Segoe UI, system-ui, sans-serif"

pio.templates["p6"] = go.layout.Template(layout={
    "font": {"family": FONT, "size": 13, "color": INK},
    "colorway": [PLANNED, ACTUAL, "#00B894", "#6A4CE2"],
    "paper_bgcolor": "rgba(0,0,0,0)", "plot_bgcolor": "rgba(0,0,0,0)",
    "hoverlabel": {"bgcolor": "#fff", "bordercolor": AXIS, "font": {"family": FONT, "size": 13, "color": INK}},
    "xaxis": {"gridcolor": GRID, "linecolor": AXIS, "zerolinecolor": AXIS, "tickfont": {"color": MUTE, "size": 12},
              "title": {"font": {"color": MUTE, "size": 12}}, "ticks": "", "automargin": True},
    "yaxis": {"gridcolor": GRID, "linecolor": AXIS, "zerolinecolor": AXIS, "tickfont": {"color": MUTE, "size": 12},
              "title": {"font": {"color": MUTE, "size": 12}}, "ticks": "", "automargin": True},
    "barcornerradius": 4,
})


def _base(fig: go.Figure, title: str, height: int = 380, subtitle: str | None = None) -> go.Figure:
    sub = f"<br><span style='font-size:12px;color:{MUTE};font-weight:400'>{subtitle}</span>" if subtitle else ""
    fig.update_layout(
        template="p6",
        title={"text": f"<b>{title}</b>{sub}", "x": 0.0, "xanchor": "left", "yref": "container", "y": 1.0, "yanchor": "top",
               "pad": {"t": 12},
               "font": {"size": 16, "color": "#14325C"}},
        height=height,
        margin={"l": 8, "r": 28, "t": 88 if subtitle else 64, "b": 10},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.01, "xanchor": "right", "x": 0.99,
                "font": {"size": 12, "color": INK}, "bgcolor": "rgba(0,0,0,0)", "itemclick": "toggle"},
    )
    return fig


def empty(title: str, msg: str = "No data for the current selection") -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=msg, showarrow=False, font={"size": 14, "color": MUTE})
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _base(fig, title, 300)


def _sv_color(v: float, tol: float, behind: float) -> str:
    return RAG_COLORS["Behind"] if v < -behind else RAG_COLORS["Watch"] if v < -tol else RAG_COLORS["On Track"]


def _short(label: str) -> str:
    """'DLLB-WRD-0014 – Roads and Pavings' -> 'Roads and Pavings' (the code stays in the hover)."""
    parts = re.split(r"\s[–-]\s", label, maxsplit=1)
    return parts[1] if len(parts) == 2 and re.search(r"\d", parts[0]) else label


def _wrap(label: str, width: int, lines: int = 3) -> str:
    w = textwrap.wrap(label, width) or [label]
    if len(w) > lines:
        w = w[:lines]
        w[-1] = w[-1][: width - 1].rstrip() + "…"
    return "<br>".join(w)


# ---- S-curve ----------------------------------------------------------------------------
def s_curve(sc: pd.DataFrame, data_date) -> go.Figure:
    if sc.empty:
        return empty("Overall project S-curve")
    dd = pd.Timestamp(data_date).normalize()
    fig = go.Figure()
    past = sc[sc.date <= dd]
    fig.add_scatter(x=sc.date, y=sc.planned, name="Planned", mode="lines", line={"color": PLANNED, "width": 2.5},
                    hovertemplate="%{y:.1f}%<extra>Planned</extra>")
    fig.add_scatter(x=past.date, y=past.actual, name="Actual", mode="lines", line={"color": ACTUAL, "width": 3},
                    fill="tozeroy", fillcolor="rgba(244,114,48,.08)", hovertemplate="%{y:.1f}%<extra>Actual</extra>")
    at = sc[sc.date == dd]
    if not at.empty:
        p, a = float(at.planned.iloc[0]), float(at.actual.iloc[0])
        fig.add_shape(type="line", x0=dd, x1=dd, y0=a, y1=p, line={"color": BAD if a < p else GOOD, "width": 2})
        fig.add_scatter(x=[dd, dd], y=[p, a], mode="markers", showlegend=False, hoverinfo="skip",
                        marker={"size": 10, "color": [PLANNED, ACTUAL], "line": {"color": "#fff", "width": 2}})
        fig.add_annotation(x=dd, y=(p + a) / 2, text=f"<b>{a - p:+.1f} pp</b>", showarrow=False, xanchor="left", xshift=10,
                           font={"size": 13, "color": BAD if a < p else GOOD}, bgcolor="rgba(255,255,255,.9)",
                           bordercolor=BAD if a < p else GOOD, borderwidth=1, borderpad=3)
        fig.add_annotation(x=dd, y=p, text=f"Planned <b>{p:.1f}%</b>", showarrow=False, xanchor="right", xshift=-10, yshift=10,
                           font={"size": 12, "color": INK})
        fig.add_annotation(x=dd, y=a, text=f"Actual <b>{a:.1f}%</b>", showarrow=False, xanchor="right", xshift=-10, yshift=-10,
                           font={"size": 12, "color": INK})
    fig.add_shape(type="line", x0=dd, x1=dd, y0=0, y1=1, yref="paper", line={"color": MUTE, "dash": "dot", "width": 1}, layer="below")
    fig.add_annotation(x=dd, y=1, yref="paper", text=f"Data date {dd:%d %b %Y}", showarrow=False, xanchor="left", yanchor="top",
                       xshift=6, font={"size": 11, "color": MUTE})
    fig.update_yaxes(title="Cumulative weighted progress", range=[0, 104], ticksuffix="%", dtick=20)
    fig.update_xaxes(tickformat="%b %Y", showgrid=False, showline=True)
    fig.update_layout(hovermode="x unified")
    return _base(fig, "Overall project S-curve", 430, "Cumulative planned vs actual weighted progress")


# ---- planned vs actual (vertical columns + variance strip) ------------------------------
def planned_actual_bars(df: pd.DataFrame, label_col: str, title: str, horizontal: bool = False,
                        tol: float = 1.0, behind: float = 5.0, max_label: int = 46, top: int | None = None) -> go.Figure:
    """Vertical grouped columns (planned vs actual) sorted worst variance first, with a
    variance strip underneath that shares the category axis."""
    if df.empty:
        return empty(title)
    df = df.copy()
    has_sv = "Variance (pp)" in df.columns and df["Variance (pp)"].notna().any()
    df = df.sort_values("Variance (pp)" if has_sv else "Planned %", ascending=has_sv, na_position="last")
    if top:
        df = df.head(top)
    full = df[label_col].astype(str)
    n = len(df)
    short = full.map(_short)
    if n <= 10:
        ticks = short.map(lambda s: _wrap(s, 18))
        angle = 0
    elif n <= 22:
        ticks = short.map(lambda s: _wrap(s, 10, 4))
        angle = 0
    else:
        ticks = short.map(lambda s: s if len(s) <= 26 else s[:25] + "…")
        angle = -40
    # unique tick keys (wrapped labels could collide) - keep display text via ticktext
    keys = [f"c{i}" for i in range(n)]
    if has_sv:
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.74, 0.26], vertical_spacing=0.06)
        sub = {"row": 1, "col": 1}
    else:
        fig, sub = go.Figure(), {}
    for name, col, color in (("Planned", "Planned %", PLANNED), ("Actual", "Actual %", ACTUAL)):
        vals = df[col].round(1)
        show_text = n <= 10 or (name == "Actual" and n <= 24)  # selective labels; the rest is in the hover
        fig.add_bar(x=keys, y=vals, name=name, marker={"color": color, "line": {"color": "#fff", "width": 1}},
                    text=vals if show_text else None, texttemplate="%{text:.0f}%" if show_text else None,
                    textposition="outside", textfont={"size": 11, "color": INK}, cliponaxis=False,
                    customdata=full, hovertemplate="<b>%{customdata}</b><br>" + name + ": %{y:.1f}%<extra></extra>", **sub)
    fig.update_yaxes(range=[0, 112], ticksuffix="%", dtick=25, title="Weighted progress", **sub)
    if has_sv:
        v = df["Variance (pp)"].fillna(0)
        fig.add_bar(x=keys, y=v, name="Variance", showlegend=False, marker_color=[_sv_color(x, tol, behind) for x in v],
                    text=[f"{x:+.1f}" for x in v], textposition="outside", textfont={"size": 11, "color": INK}, cliponaxis=False,
                    customdata=full, hovertemplate="<b>%{customdata}</b><br>Variance: %{y:+.1f} pp<extra></extra>", row=2, col=1)
        span = max(abs(v.min()), abs(v.max()), 5) * 1.35
        fig.update_yaxes(range=[min(-span, v.min() * 1.35), max(span * 0.25, v.max() * 1.4)], title="Variance (pp)",
                         zeroline=True, zerolinewidth=1.5, zerolinecolor=MUTE, row=2, col=1)
        fig.update_xaxes(showticklabels=False, row=1, col=1)
        fig.update_xaxes(tickmode="array", tickvals=keys, ticktext=list(ticks), tickangle=angle, tickfont={"size": 11 if n > 10 else 12}, row=2, col=1)
    else:
        fig.update_xaxes(tickmode="array", tickvals=keys, ticktext=list(ticks), tickangle=angle, tickfont={"size": 11 if n > 10 else 12})
    fig.update_xaxes(showgrid=False, type="category")
    fig.update_layout(barmode="group", bargap=0.28 if n > 6 else 0.4, bargroupgap=0.08, hovermode="closest")
    lines = max(t.count("<br>") + 1 for t in ticks) if angle == 0 else 3
    height = 470 + (130 if has_sv else 0) + 14 * lines
    subtitle = "Sorted by variance – largest shortfall on the left · colour of variance bar = status" if has_sv else None
    return _base(fig, title, height, subtitle)


# ---- status ------------------------------------------------------------------------------
def status_doughnut(counts: dict[str, int]) -> go.Figure:
    total = sum(counts.values())
    if not total:
        return empty("Activity status")
    labels = list(counts)
    fig = go.Figure(go.Pie(
        labels=[f"{k}  ·  {counts[k]:,}" for k in labels], values=[counts[k] for k in labels], hole=0.66, sort=False, direction="clockwise",
        marker={"colors": [STATUS_COLORS.get(k, NEUTRAL) for k in labels], "line": {"color": "#fff", "width": 3}},
        texttemplate="%{percent:.0%}", textposition="inside", insidetextfont={"size": 13, "color": "#fff"},
        hovertemplate="%{label}<br>%{percent}<extra></extra>"))
    fig.add_annotation(text=f"<b style='font-size:26px'>{total:,}</b><br><span style='color:{MUTE}'>activities</span>",
                       showarrow=False, font={"size": 13})
    fig = _base(fig, "Activity status", 430, "Share of activities by P6 status")
    fig.update_layout(uniformtext_minsize=11, uniformtext_mode="hide", margin={"l": 20, "r": 20, "t": 88, "b": 10},
                      legend={"orientation": "h", "x": 0.5, "xanchor": "center", "y": -0.04, "yanchor": "top"})
    return fig


# ---- resources ---------------------------------------------------------------------------
def resource_chart(rr: pd.DataFrame, top: int = 15) -> go.Figure:
    if rr.empty:
        return empty("Resource utilisation")
    df = rr.head(top).iloc[::-1]
    lab = df["Resource"].astype(str).map(lambda s: s if len(s) <= 34 else s[:33] + "…")
    fig = go.Figure()
    fig.add_bar(y=lab, x=df["Actual Units"], name="Actual consumed", orientation="h", marker={"color": ACTUAL, "line": {"color": "#fff", "width": 1}},
                customdata=df["Resource"], hovertemplate="<b>%{customdata}</b><br>Actual: %{x:,.0f}<extra></extra>")
    fig.add_bar(y=lab, x=df["Remaining Units"], name="Remaining", orientation="h", marker={"color": "#B6D5F8", "line": {"color": "#fff", "width": 1}},
                customdata=df["Resource"], hovertemplate="<b>%{customdata}</b><br>Remaining: %{x:,.0f}<extra></extra>")
    fig.add_scatter(y=lab, x=df["Budget Units"], name="Budget", mode="markers",
                    marker={"symbol": "line-ns", "size": 18, "line": {"color": INK, "width": 2.5}},
                    customdata=df["Resource"], hovertemplate="<b>%{customdata}</b><br>Budget: %{x:,.0f}<extra></extra>")
    fig.update_layout(barmode="stack", bargap=0.3, legend_traceorder="normal")
    fig.update_xaxes(title="Resource units", tickformat="~s")
    fig.update_yaxes(showgrid=False)
    return _base(fig, f"Resource utilisation (top {min(top, len(rr))} by budget)", max(380, 110 + 34 * len(df)),
                 "Actual + remaining units vs budget marker")


# ---- monthly (two single-axis charts instead of one dual-axis chart) -----------------------
def monthly_chart(m: pd.DataFrame) -> go.Figure:
    if m.empty:
        return empty("Monthly progress")
    x = pd.to_datetime(m["Month"], format="%b-%Y")
    fig = go.Figure()
    fig.add_bar(x=x, y=m["Planned % (month)"], name="Planned", marker_color=PLANNED, hovertemplate="%{y:.2f}%<extra>Planned</extra>")
    fig.add_bar(x=x, y=m["Actual % (month)"], name="Actual", marker_color=ACTUAL, hovertemplate="%{y:.2f}%<extra>Actual</extra>")
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.05, hovermode="x unified")
    fig.update_yaxes(title="Progress in month (% of project)", ticksuffix="%")
    fig.update_xaxes(tickformat="%b %Y", showgrid=False)
    return _base(fig, "Monthly progress", 380, "Weighted progress earned in each month")


def monthly_cumulative(m: pd.DataFrame) -> go.Figure:
    if m.empty:
        return empty("Cumulative progress by month")
    x = pd.to_datetime(m["Month"], format="%b-%Y")
    fig = go.Figure()
    fig.add_scatter(x=x, y=m["Planned % (cumulative)"], name="Planned", mode="lines+markers", line={"color": PLANNED, "width": 2.5},
                    marker={"size": 6}, hovertemplate="%{y:.1f}%<extra>Planned</extra>")
    fig.add_scatter(x=x, y=m["Actual % (cumulative)"], name="Actual", mode="lines+markers", line={"color": ACTUAL, "width": 2.5},
                    marker={"size": 6}, hovertemplate="%{y:.1f}%<extra>Actual</extra>")
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(title="Cumulative progress", range=[0, 104], ticksuffix="%", dtick=20)
    fig.update_xaxes(tickformat="%b %Y", showgrid=False)
    return _base(fig, "Cumulative progress by month", 380, "Month-end cumulative planned vs actual")


# ---- delays ------------------------------------------------------------------------------
def delay_charts(d: pd.DataFrame, top: int = 15) -> tuple[go.Figure, go.Figure, go.Figure]:
    delayed = d[d.delayed]
    if delayed.empty:
        e = empty("Delayed activities")
        return e, e, e
    t = delayed.assign(_s=delayed.finish_slip_d.fillna(0)).nlargest(top, "_s").iloc[::-1]
    lab = t.task_code + "  " + t.task_name.str.slice(0, 34)
    f1 = go.Figure(go.Bar(y=lab, x=t._s, orientation="h", marker_color=BAD, text=t._s.round(0).astype(int), textposition="outside",
                          textfont={"size": 11, "color": INK}, cliponaxis=False, customdata=t.task_name + "<br>" + t.delay_reason.fillna(""),
                          hovertemplate="<b>%{y}</b><br>Finish slip: %{x:.0f} d<br>%{customdata}<extra></extra>"))
    f1.update_xaxes(title="Finish slip vs baseline (calendar days)")
    f1.update_yaxes(showgrid=False, tickfont={"size": 11})
    _base(f1, f"Top {len(t)} activities by finish slip", max(380, 110 + 30 * len(t)), "Calendar days later than baseline finish")

    reasons = {
        "Behind<br>progress": int(delayed.behind.sum()),
        "Late /<br>not started": int(delayed.late_start.sum()),
        "Finish later<br>than baseline": int(delayed.late_finish.sum()),
        "Planned finish<br>passed": int(delayed.overdue.sum()),
    }
    f2 = go.Figure(go.Bar(x=list(reasons), y=list(reasons.values()), marker_color=BAD, text=[f"{v:,}" for v in reasons.values()],
                          textposition="outside", textfont={"size": 12, "color": INK}, cliponaxis=False,
                          hovertemplate="%{x}: %{y:,}<extra></extra>"))
    f2.update_yaxes(title="Activities", rangemode="tozero")
    f2.update_xaxes(showgrid=False, tickangle=0)
    f2.update_layout(bargap=0.45)
    _base(f2, "Delay drivers", max(380, 110 + 30 * len(t)), "An activity can have several drivers")

    by = delayed.groupby("wbs_l1").size().sort_values(ascending=False)
    f3 = go.Figure(go.Bar(x=[_wrap(str(i), 12, 4) for i in by.index], y=by.values, marker_color=WARN, text=[f"{v:,}" for v in by.values],
                          textposition="outside", textfont={"size": 12, "color": INK}, cliponaxis=False,
                          customdata=list(by.index), hovertemplate="<b>%{customdata}</b><br>Delayed: %{y:,}<extra></extra>"))
    f3.update_yaxes(title="Delayed activities")
    f3.update_xaxes(showgrid=False, tickangle=0)
    f3.update_layout(bargap=0.4)
    _base(f3, "Delayed activities by WBS", 380)
    return f1, f2, f3


# ---- criticality -------------------------------------------------------------------------
def critical_charts(d: pd.DataFrame) -> tuple[go.Figure, go.Figure]:
    openx = d[~d.is_completed]
    if openx.empty:
        e = empty("Critical activities")
        return e, e
    order = ["Critical", "Near-critical", "Non-critical", "Float unknown"]
    vc = openx.criticality.value_counts().reindex(order).fillna(0).astype(int)
    f1 = go.Figure(go.Bar(x=vc.index, y=vc.values, marker_color=[CRIT_COLORS[k] for k in vc.index], text=[f"{v:,}" for v in vc.values],
                          textposition="outside", textfont={"size": 12, "color": INK}, cliponaxis=False,
                          hovertemplate="%{x}: %{y:,}<extra></extra>"))
    f1.update_yaxes(title="Open activities", rangemode="tozero")
    f1.update_xaxes(showgrid=False)
    f1.update_layout(bargap=0.45)
    _base(f1, "Open activities by criticality", 380, "Critical: total float ≤ 0 d")
    tf = openx.tf_days.dropna().clip(-60, 120)
    if tf.empty:
        return f1, empty("Total float distribution", "No total float values in the file")
    f2 = go.Figure(go.Histogram(x=tf, nbinsx=36, marker={"color": PLANNED, "line": {"color": "#fff", "width": 1}},
                                hovertemplate="Float %{x} d<br>%{y:,} activities<extra></extra>"))
    f2.add_vline(x=0, line_dash="dash", line_color=BAD, annotation_text="0 d", annotation_position="top",
                 annotation_font={"size": 11, "color": BAD})
    f2.update_xaxes(title="Total float (days, clipped to −60 … 120)", showgrid=False)
    f2.update_yaxes(title="Open activities")
    _base(f2, "Total float distribution", 380, "Open activities only")
    return f1, f2
