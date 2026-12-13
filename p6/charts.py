"""Plotly figures with one consistent visual language."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

PLANNED, ACTUAL = "#4C78A8", "#F58518"
STATUS_COLORS = {"Completed": "#2E8B57", "In Progress": "#4C78A8", "Not Started": "#A0A7B4"}
RAG_COLORS = {"Behind": "#D64545", "Watch": "#E8A33D", "On Track": "#2E8B57", "Ahead": "#2E8B57", "Complete": "#2E8B57", "n/a": "#A0A7B4"}
CRIT_COLORS = {"Critical": "#D64545", "Near-critical": "#E8A33D", "Non-critical": "#7FA6C9", "Float unknown": "#A0A7B4", "Completed": "#2E8B57"}


def _base(fig: go.Figure, title: str, height: int = 380) -> go.Figure:
    fig.update_layout(
        title={"text": title, "x": 0.0, "font": {"size": 15, "color": "#14325C"}},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=height,
        margin={"l": 10, "r": 10, "t": 50, "b": 10},
        legend={"orientation": "h", "y": -0.18},
        template="plotly_white",
        font={"family": "Inter, Segoe UI, sans-serif", "size": 12},
        hoverlabel={"font_size": 12},
    )
    fig.update_xaxes(gridcolor="#EDF1F6", zerolinecolor="#D5DCE6")
    fig.update_yaxes(gridcolor="#EDF1F6", zerolinecolor="#D5DCE6")
    return fig


def empty(title: str, msg: str = "No data for the current selection") -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=msg, showarrow=False, font={"size": 14, "color": "#7a8394"})
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _base(fig, title, 300)


def s_curve(sc: pd.DataFrame, data_date) -> go.Figure:
    if sc.empty:
        return empty("Overall project S-curve")
    fig = go.Figure()
    fig.add_scatter(x=sc.date, y=sc.planned, name="Planned (baseline)", mode="lines", line={"color": PLANNED, "width": 3})
    fig.add_scatter(x=sc.date, y=sc.actual, name="Actual (reconstructed)", mode="lines", line={"color": ACTUAL, "width": 3})
    dd = pd.Timestamp(data_date)
    fig.add_shape(type="line", x0=dd, x1=dd, y0=0, y1=1, yref="paper", line={"color": "#555", "dash": "dash", "width": 1.5})
    fig.add_annotation(x=dd, y=1, yref="paper", text=f"Data date {dd:%d-%b-%Y}", showarrow=False, yanchor="bottom", font={"size": 11})
    fig.update_yaxes(title="Cumulative weighted progress (%)", range=[0, 102], ticksuffix="%")
    fig.update_layout(hovermode="x unified")
    return _base(fig, "Overall project S-curve", 420)


def planned_actual_bars(df: pd.DataFrame, label_col: str, title: str, horizontal: bool = True) -> go.Figure:
    if df.empty:
        return empty(title)
    df = (df.sort_values("Planned %", ascending=True) if horizontal else df).copy()
    full = df[label_col].astype(str)
    df["_lab"] = full.where(full.str.len() <= 28, full.str.slice(0, 27) + "…")
    fig = go.Figure()
    kw = {"orientation": "h"} if horizontal else {}
    x_p, y_p = (df["Planned %"], df["_lab"]) if horizontal else (df["_lab"], df["Planned %"])
    x_a, y_a = (df["Actual %"], df["_lab"]) if horizontal else (df["_lab"], df["Actual %"])
    fig.add_bar(x=x_p, y=y_p, name="Planned", marker_color=PLANNED, text=df["Planned %"].round(1), texttemplate="%{text}%",
                hovertext=full, hovertemplate="%{hovertext}<br>Planned %{value:.1f}%<extra></extra>", **kw)
    fig.add_bar(x=x_a, y=y_a, name="Actual", marker_color=ACTUAL, text=df["Actual %"].round(1), texttemplate="%{text}%",
                hovertext=full, hovertemplate="%{hovertext}<br>Actual %{value:.1f}%<extra></extra>", **kw)
    fig.update_layout(barmode="group")
    (fig.update_xaxes if horizontal else fig.update_yaxes)(range=[0, 115], ticksuffix="%", title="Weighted progress")
    if horizontal:
        fig.update_yaxes(automargin=True)
    return _base(fig, title, max(320, 60 + 55 * len(df)) if horizontal else 380)


def status_doughnut(counts: dict[str, int]) -> go.Figure:
    if not sum(counts.values()):
        return empty("Activity status")
    labels = list(counts)
    fig = go.Figure(go.Pie(labels=labels, values=[counts[k] for k in labels], hole=0.58,
                           marker={"colors": [STATUS_COLORS.get(k, "#999") for k in labels]}, sort=False, textinfo="value+percent"))
    fig.add_annotation(text=f"<b>{sum(counts.values()):,}</b><br>activities", showarrow=False, font={"size": 14})
    return _base(fig, "Activity status", 360)


def resource_chart(rr: pd.DataFrame, top: int = 15) -> go.Figure:
    if rr.empty:
        return empty("Resource utilisation")
    df = rr.head(top).iloc[::-1]
    fig = go.Figure()
    fig.add_bar(y=df["Resource"], x=df["Actual Units"], name="Actual consumed", orientation="h", marker_color=ACTUAL)
    fig.add_bar(y=df["Resource"], x=df["Remaining Units"], name="Remaining", orientation="h", marker_color="#BFD3E6")
    fig.add_scatter(y=df["Resource"], x=df["Budget Units"], name="Budget", mode="markers",
                    marker={"symbol": "diamond", "size": 11, "color": "#1F3A5F"})
    fig.update_layout(barmode="stack")
    fig.update_xaxes(title="Resource units")
    return _base(fig, f"Resource utilisation: actual + remaining vs budget (top {min(top, len(rr))})", max(340, 60 + 40 * len(df)))


def monthly_chart(m: pd.DataFrame) -> go.Figure:
    if m.empty:
        return empty("Monthly progress")
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    x = pd.to_datetime(m["Month"], format="%b-%Y")
    fig.add_bar(x=x, y=m["Planned % (month)"], name="Planned (month)", marker_color=PLANNED, opacity=0.85, secondary_y=False)
    fig.add_bar(x=x, y=m["Actual % (month)"], name="Actual (month)", marker_color=ACTUAL, opacity=0.9, secondary_y=False)
    fig.add_scatter(x=x, y=m["Planned % (cumulative)"], name="Planned (cum.)", mode="lines+markers", line={"color": PLANNED, "width": 2.5}, secondary_y=True)
    fig.add_scatter(x=x, y=m["Actual % (cumulative)"], name="Actual (cum.)", mode="lines+markers", line={"color": ACTUAL, "width": 2.5}, secondary_y=True)
    fig.update_layout(barmode="group", hovermode="x unified")
    fig.update_yaxes(title="Monthly progress (% of project)", ticksuffix="%", secondary_y=False)
    fig.update_yaxes(title="Cumulative (%)", range=[0, 102], ticksuffix="%", secondary_y=True, showgrid=False)
    fig.update_xaxes(tickformat="%b %Y")
    return _base(fig, "Monthly planned vs actual progress", 420)


def delay_charts(d: pd.DataFrame, top: int = 15) -> tuple[go.Figure, go.Figure, go.Figure]:
    delayed = d[d.delayed]
    if delayed.empty:
        e = empty("Delayed activities")
        return e, e, e
    t = delayed.assign(_s=delayed.finish_slip_d.fillna(0)).nlargest(top, "_s").iloc[::-1]
    f1 = go.Figure(go.Bar(y=t.task_code + "  " + t.task_name.str.slice(0, 34), x=t._s, orientation="h",
                          marker_color="#D64545", hovertext=t.delay_reason))
    f1.update_xaxes(title="Finish slip vs baseline (calendar days)")
    _base(f1, f"Top {len(t)} activities by finish slip", max(320, 70 + 30 * len(t)))

    reasons = {
        "Behind progress": int(delayed.behind.sum()),
        "Late / not started": int(delayed.late_start.sum()),
        "Finish later than baseline": int(delayed.late_finish.sum()),
        "Planned finish passed": int(delayed.overdue.sum()),
    }
    f2 = go.Figure(go.Bar(x=list(reasons), y=list(reasons.values()), marker_color="#D64545", text=list(reasons.values()), textposition="outside"))
    f2.update_yaxes(title="Activities")
    _base(f2, "Delay drivers (an activity can have several)", 340)

    by = delayed.groupby("wbs_l1").size().sort_values()
    f3 = go.Figure(go.Bar(y=by.index, x=by.values, orientation="h", marker_color="#E8A33D", text=by.values, textposition="outside"))
    f3.update_xaxes(title="Delayed activities")
    _base(f3, "Delayed activities by WBS", max(300, 80 + 45 * len(by)))
    return f1, f2, f3


def critical_charts(d: pd.DataFrame) -> tuple[go.Figure, go.Figure]:
    openx = d[~d.is_completed]
    if openx.empty:
        e = empty("Critical activities")
        return e, e
    order = ["Critical", "Near-critical", "Non-critical", "Float unknown"]
    vc = openx.criticality.value_counts().reindex(order).fillna(0)
    f1 = go.Figure(go.Bar(x=vc.index, y=vc.values, marker_color=[CRIT_COLORS[k] for k in vc.index], text=vc.values.astype(int), textposition="outside"))
    f1.update_yaxes(title="Open activities")
    _base(f1, "Open activities by criticality", 340)
    tf = openx.tf_days.dropna().clip(-60, 120)
    if tf.empty:
        return f1, empty("Total float distribution", "No total float values in the file")
    f2 = go.Figure(go.Histogram(x=tf, nbinsx=30, marker_color=PLANNED))
    f2.add_vline(x=0, line_dash="dash", line_color="#D64545")
    f2.update_xaxes(title="Total float (days, clipped to -60 … 120)")
    f2.update_yaxes(title="Open activities")
    _base(f2, "Total float distribution (open activities)", 340)
    return f1, f2
