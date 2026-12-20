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
        title={"text": f"<b>{title}</b>", "x": 0.0, "xanchor": "left", "y": 0.97, "font": {"size": 17, "color": "#14325C"}},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=height,
        margin={"l": 10, "r": 16, "t": 62, "b": 14},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.0, "xanchor": "right", "x": 1.0, "font": {"size": 13}},
        template="plotly_white",
        font={"family": "Inter, Segoe UI, sans-serif", "size": 13, "color": "#27324A"},
        hoverlabel={"font_size": 13},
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
    dd = pd.Timestamp(data_date).normalize()
    fig = go.Figure()
    fig.add_scatter(x=sc.date, y=sc.planned, name="Planned (baseline)", mode="lines", line={"color": PLANNED, "width": 3.5},
                    hovertemplate="%{y:.1f}%<extra>Planned</extra>")
    fig.add_scatter(x=sc.date, y=sc.actual, name="Actual (from actual dates)", mode="lines", line={"color": ACTUAL, "width": 3.5},
                    hovertemplate="%{y:.1f}%<extra>Actual</extra>")
    at = sc[sc.date == dd]
    if not at.empty:
        p, a = float(at.planned.iloc[0]), float(at.actual.iloc[0])
        fig.add_scatter(x=[dd, dd], y=[p, a], mode="markers", showlegend=False, hoverinfo="skip",
                        marker={"size": 11, "color": [PLANNED, ACTUAL], "line": {"color": "#fff", "width": 2}})
        fig.add_shape(type="line", x0=dd, x1=dd, y0=a, y1=p, line={"color": "#D64545", "width": 2.5})
        fig.add_annotation(x=dd, y=(p + a) / 2, text=f"<b>{a - p:+.1f} pp</b>", showarrow=False, xanchor="left", xshift=10,
                           font={"size": 14, "color": "#D64545" if a < p else "#2E8B57"}, bgcolor="rgba(255,255,255,.85)")
        fig.add_annotation(x=dd, y=p, text=f"<b>{p:.1f}%</b>", showarrow=False, xanchor="right", xshift=-10, yshift=8, font={"size": 13, "color": PLANNED})
        fig.add_annotation(x=dd, y=a, text=f"<b>{a:.1f}%</b>", showarrow=False, xanchor="right", xshift=-10, yshift=-8, font={"size": 13, "color": ACTUAL})
    fig.add_shape(type="line", x0=dd, x1=dd, y0=0, y1=1, yref="paper", line={"color": "#6B7487", "dash": "dot", "width": 1.5}, layer="below")
    fig.add_annotation(x=dd, y=0.02, yref="paper", text=f"Data date {dd:%d %b %Y}", showarrow=False, xanchor="left", xshift=6,
                       font={"size": 12, "color": "#6B7487"})
    fig.update_yaxes(title="Cumulative weighted progress", range=[0, 103], ticksuffix="%", tickfont={"size": 13})
    fig.update_xaxes(tickformat="%b %Y", tickfont={"size": 13})
    fig.update_layout(hovermode="x unified")
    return _base(fig, "Overall project S-curve", 440)


def _sv_color(v: float, tol: float, behind: float) -> str:
    return RAG_COLORS["Behind"] if v < -behind else RAG_COLORS["Watch"] if v < -tol else RAG_COLORS["On Track"]


def planned_actual_bars(df: pd.DataFrame, label_col: str, title: str, horizontal: bool = True,
                        tol: float = 1.0, behind: float = 5.0, max_label: int = 46) -> go.Figure:
    """Planned vs actual bars; worst variance on top, with a coloured variance panel alongside."""
    if df.empty:
        return empty(title)
    df = df.copy()
    has_sv = horizontal and "Variance (pp)" in df.columns and df["Variance (pp)"].notna().any()
    if horizontal:  # plotly draws the first row at the bottom -> sort so the worst is on top
        df = df.sort_values("Variance (pp)" if has_sv else "Planned %", ascending=not has_sv,
                            na_position="first")
    full = df[label_col].astype(str)
    lab = full.where(full.str.len() <= max_label, full.str.slice(0, max_label - 1) + "…")
    n = len(df)
    if has_sv:
        fig = make_subplots(rows=1, cols=2, shared_yaxes=True, column_widths=[0.72, 0.28], horizontal_spacing=0.025)
        sub = {"row": 1, "col": 1}
    else:
        fig, sub = go.Figure(), {}
    kw = {"orientation": "h"} if horizontal else {}
    for name, col, color in (("Planned", "Planned %", PLANNED), ("Actual", "Actual %", ACTUAL)):
        x, y = (df[col], lab) if horizontal else (lab, df[col])
        fig.add_bar(x=x, y=y, name=name, marker_color=color, text=df[col].round(1), texttemplate="%{text}%", textposition="outside",
                    textfont={"size": 12, "color": "#27324A"}, cliponaxis=False, hovertext=full,
                    hovertemplate="%{hovertext}<br>" + name + " %{text}%<extra></extra>", **kw, **sub)
    if has_sv:
        v = df["Variance (pp)"].fillna(0)
        fig.add_bar(x=v, y=lab, orientation="h", name="Variance", showlegend=False, text=[f"{x:+.1f}" for x in v], textposition="outside",
                    textfont={"size": 13, "color": "#27324A"}, cliponaxis=False, marker_color=[_sv_color(x, tol, behind) for x in v],
                    hovertext=full, hovertemplate="%{hovertext}<br>Variance %{x:+.1f} pp<extra></extra>", row=1, col=2)
        span = max(abs(v.min()), abs(v.max()), 5) * 1.45
        fig.update_xaxes(range=[-span, span], zeroline=True, zerolinewidth=2, zerolinecolor="#6B7487", showticklabels=False,
                         title="Variance vs plan (pp)", row=1, col=2)
        fig.update_xaxes(range=[0, 128], ticksuffix="%", title="Weighted progress", row=1, col=1)
        fig.update_yaxes(automargin=True, tickfont={"size": 13}, row=1, col=1)
        fig.update_layout(bargap=0.32)
    elif horizontal:
        fig.update_xaxes(range=[0, 128], ticksuffix="%")
        fig.update_yaxes(automargin=True, tickfont={"size": 13})
    else:
        fig.update_yaxes(range=[0, 118], ticksuffix="%")
    fig.update_layout(barmode="group", bargap=0.32, bargroupgap=0.06)
    return _base(fig, title, max(360, 130 + 62 * n) if horizontal else 400)


def status_doughnut(counts: dict[str, int]) -> go.Figure:
    total = sum(counts.values())
    if not total:
        return empty("Activity status")
    labels = list(counts)
    fig = go.Figure(go.Pie(
        labels=[f"{k}  ·  {counts[k]:,}" for k in labels], values=[counts[k] for k in labels], hole=0.62, sort=False, direction="clockwise",
        marker={"colors": [STATUS_COLORS.get(k, "#999") for k in labels], "line": {"color": "#fff", "width": 3}},
        texttemplate="%{percent:.0%}", textposition="inside", insidetextfont={"size": 14, "color": "#fff"},
        hovertemplate="%{label}<br>%{percent}<extra></extra>"))
    fig.update_layout(uniformtext_minsize=12, uniformtext_mode="hide", legend={"orientation": "v", "x": 0.5, "xanchor": "center", "y": -0.02, "yanchor": "top"})
    fig.add_annotation(text=f"<b style='font-size:26px'>{total:,}</b><br><span style='color:#65708A'>activities</span>", showarrow=False, font={"size": 14})
    return _base(fig, "Activity status", 440)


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
