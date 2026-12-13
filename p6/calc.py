"""Progress, schedule-performance and roll-up calculations.

Conventions
-----------
* Every percentage is expressed on a 0-100 scale; variances are in percentage points (pp).
* Dates are treated at calendar-day granularity and are inclusive of the start and finish day.
* Overall / group progress is ALWAYS weighted:  sum(weight_i * progress_i) / sum(weight_i).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .model import ProjectData

WEIGHT_LABELS = {
    "units": "Budgeted resource units",
    "duration": "Original duration (days)",
    "count": "Activity count (equal weight)",
}
STATUS_ORDER = ["Completed", "In Progress", "Not Started"]
NO_CODE = "(no code assigned)"


@dataclass(frozen=True)
class Config:
    weight_basis: str = "units"  # units | duration | count
    tolerance_pp: float = 1.0  # |SV| inside this band is "On Track"
    behind_pp: float = 5.0  # SV below -behind_pp is "Behind"
    critical_float_days: float = 0.0  # total float <= this -> critical
    near_critical_days: float = 10.0  # float above critical and <= this -> near-critical


@dataclass
class Filters:
    wbs: list[str] = field(default_factory=list)
    sub_wbs: list[str] = field(default_factory=list)
    code_type: str | None = None
    code_values: list[str] = field(default_factory=list)
    disc_type: str | None = None
    disc_values: list[str] = field(default_factory=list)
    resources: list[str] = field(default_factory=list)
    rsrc_types: list[str] = field(default_factory=list)
    statuses: list[str] = field(default_factory=list)
    period: tuple[pd.Timestamp, pd.Timestamp] | None = None
    include_special: bool = True  # Level-of-Effort and WBS-summary activities


# --------------------------------------------------------------------------- date maths
_EPOCH = pd.Timestamp("1970-01-01")


def _day(s: pd.Series) -> np.ndarray:
    """Midnight-normalised date as float days since epoch (NaN for missing)."""
    s = pd.to_datetime(s)
    return ((s.dt.normalize() - _EPOCH) / pd.Timedelta(1, "D")).to_numpy(dtype=float)


def _frac(start: np.ndarray, end_incl: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Linear completed fraction in [0,1] of the interval [start, end_incl+1) at instants ``t``.

    ``t`` are instants expressed in epoch-days (end of day X is X+1). Returns (n, len(t)); NaN where
    the interval is undefined.
    """
    s, e = start[:, None], (end_incl + 1.0)[:, None]
    t = np.asarray(t, dtype=float)[None, :]
    span = e - s
    with np.errstate(invalid="ignore", divide="ignore"):
        f = np.where(span > 0, (t - s) / span, (t >= e).astype(float))
    f = np.clip(f, 0.0, 1.0)
    return np.where(np.isnan(s) | np.isnan(e), np.nan, f)


def _day_of(ts) -> float:
    return float((pd.Timestamp(ts).normalize() - _EPOCH) / pd.Timedelta(1, "D"))


def rag(sv: np.ndarray, actual: np.ndarray, cfg: Config) -> np.ndarray:
    sv = np.asarray(sv, dtype=float)
    out = np.select(
        [np.isnan(sv), actual >= 99.995, sv >= cfg.tolerance_pp, sv >= -cfg.tolerance_pp, sv >= -cfg.behind_pp],
        ["n/a", "Complete", "Ahead", "On Track", "Watch"],
        default="Behind",
    )
    return out


# --------------------------------------------------------------------------- filtering
def apply_filters(pd_: ProjectData, f: Filters) -> tuple[pd.DataFrame, pd.DataFrame]:
    a = pd_.acts
    mask = pd.Series(True, index=a.index)
    if f.wbs:
        mask &= a.wbs_l1.isin(f.wbs)
    if f.sub_wbs:
        mask &= a.sub_wbs.isin(f.sub_wbs)
    if f.statuses:
        mask &= a.status.isin(f.statuses)
    if not f.include_special:
        mask &= ~a.task_type_code.isin(["TT_LOE", "TT_WBS"])
    # Values of the same code type are OR-ed (an activity carries one value per type);
    # different code types are AND-ed.
    wanted: dict[str, set[str]] = {}
    for ctype, cvals in ((f.code_type, f.code_values), (f.disc_type, f.disc_values)):
        if ctype and cvals:
            wanted.setdefault(ctype, set()).update(cvals)
    for ctype, cvals in wanted.items():
        c = pd_.codes
        ids = set(c.loc[(c.code_type == ctype) & c.code_value.isin(cvals), "task_id"]) if not c.empty else set()
        mask &= a.task_id.isin(ids)
    if f.period:
        lo, hi = (pd.Timestamp(x).normalize() for x in f.period)
        w_start = a[["ref_start", "act_start"]].min(axis=1)
        w_end = a[["ref_finish", "forecast_finish"]].max(axis=1)
        mask &= (w_end >= lo) & (w_start <= hi + pd.Timedelta(1, "D"))

    asg = pd_.assign[pd_.assign.task_id.isin(set(a.loc[mask, "task_id"]))]
    if f.resources:
        asg = asg[asg.resource.isin(f.resources)]
    if f.rsrc_types:
        asg = asg[asg.rsrc_type.isin(f.rsrc_types)]
    if f.resources or f.rsrc_types:
        mask &= a.task_id.isin(set(asg.task_id))
    return a[mask].copy(), asg.copy()


def explain_filters(pd_: ProjectData, f: Filters) -> list[tuple[str, int]]:
    """For each active filter, how many activities it matches on its own (to debug empty results)."""
    from dataclasses import replace

    parts = {
        "WBS": ("wbs", f.wbs), "Sub-WBS": ("sub_wbs", f.sub_wbs), "Status": ("statuses", f.statuses),
        "Resource": ("resources", f.resources), "Resource type": ("rsrc_types", f.rsrc_types),
    }
    base = Filters(include_special=f.include_special)
    out = []
    for label, (attr, val) in parts.items():
        if val:
            out.append((f"{label}: {', '.join(map(str, val))[:80]}", len(apply_filters(pd_, replace(base, **{attr: val}))[0])))
    if f.code_type and f.code_values:
        out.append((f"{f.code_type}: {', '.join(f.code_values)[:80]}", len(apply_filters(pd_, replace(base, code_type=f.code_type, code_values=f.code_values))[0])))
    if f.disc_type and f.disc_values:
        out.append((f"Discipline ({f.disc_type}): {', '.join(f.disc_values)[:80]}", len(apply_filters(pd_, replace(base, disc_type=f.disc_type, disc_values=f.disc_values))[0])))
    if f.period:
        out.append(("Date period", len(apply_filters(pd_, replace(base, period=f.period))[0])))
    return out


# --------------------------------------------------------------------------- analysis
def analyse(acts: pd.DataFrame, assign: pd.DataFrame, data_date, cfg: Config) -> pd.DataFrame:
    """Derive weights, planned/actual progress, variances and delay/critical flags per activity."""
    d = acts.copy()
    dd = pd.Timestamp(data_date).normalize()
    dd_end = _day_of(dd) + 1.0

    sums = (
        assign.groupby("task_id")[["budget_units", "actual_units", "remain_units"]].sum()
        if not assign.empty
        else pd.DataFrame(columns=["budget_units", "actual_units", "remain_units"])
    )
    for c in ["budget_units", "actual_units", "remain_units"]:
        d[c] = d.task_id.map(sums[c]).fillna(0.0) if c in sums else 0.0
    d["weight"] = {
        "units": d.budget_units,
        "duration": d.orig_dur_d.fillna(0).clip(lower=0),
        "count": pd.Series(1.0, index=d.index),
    }[cfg.weight_basis]

    pf = _frac(_day(d.ref_start), _day(d.ref_finish), np.array([dd_end]))[:, 0]
    d["no_ref_dates"] = np.isnan(pf)
    d["planned_pct"] = np.nan_to_num(pf, nan=0.0) * 100
    d["actual_pct"] = d.actual_frac * 100
    d["sv_pp"] = d.actual_pct - d.planned_pct
    d["spi"] = np.where(d.planned_pct > 0, d.actual_pct / d.planned_pct.where(d.planned_pct > 0), np.nan)

    done = d.status == "Completed"
    d["is_completed"] = done
    d["is_in_progress"] = d.status == "In Progress"
    d["is_not_started"] = d.status == "Not Started"

    ref_s, ref_f = d.ref_start.dt.normalize(), d.ref_finish.dt.normalize()
    start_for_slip = d.act_start.dt.normalize().where(d.act_start.notna() & ~d.is_not_started, dd)
    d["start_slip_d"] = (start_for_slip - ref_s).dt.days
    fin = d.act_finish.where(done & d.act_finish.notna(), d.forecast_finish)
    d["finish_slip_d"] = (fin.dt.normalize() - ref_f).dt.days
    d["overdue_d"] = np.where(~done & (ref_f < dd), (dd - ref_f).dt.days, 0)

    d["behind"] = ~done & (d.sv_pp < -cfg.tolerance_pp)
    d["late_start"] = ~done & (d.start_slip_d > 0)
    d["late_finish"] = d.finish_slip_d > 0
    d["overdue"] = ~done & (ref_f < dd)
    d["delayed"] = d.behind | d.late_start | d.late_finish | d.overdue
    reason = (
        np.where(d.behind, "Behind progress; ", "")
        + np.where(d.late_start & d.is_not_started, "Not started past planned start; ", "")
        + np.where(d.late_start & ~d.is_not_started, "Started late; ", "")
        + np.where(d.late_finish & done, "Finished later than baseline; ", "")
        + np.where(d.late_finish & ~done, "Forecast finish later than baseline; ", "")
        + np.where(d.overdue, "Planned finish passed; ", "")
    )
    d["delay_reason"] = pd.Series(reason, index=d.index).str.rstrip("; ")

    tf = d.tf_days
    d["critical"] = ~done & (tf <= cfg.critical_float_days)
    d["near_critical"] = ~done & (tf > cfg.critical_float_days) & (tf <= cfg.near_critical_days)
    d["criticality"] = np.select(
        [done, tf.isna(), d.critical, d.near_critical],
        ["Completed", "Float unknown", "Critical", "Near-critical"],
        default="Non-critical",
    )
    d["status_rag"] = rag(d.sv_pp.to_numpy(), d.actual_pct.to_numpy(), cfg)
    return d


# --------------------------------------------------------------------------- roll-ups
def _finish_rollup(out: pd.DataFrame, cfg: Config, total_weight: float) -> pd.DataFrame:
    w = out["weight"].where(out["weight"] > 0)
    out["planned_pct"] = out["_wp"] / w
    out["actual_pct"] = out["_wa"] / w
    out["sv_pp"] = out["actual_pct"] - out["planned_pct"]
    out["spi"] = out["actual_pct"] / out["planned_pct"].where(out["planned_pct"] > 0)
    out["weight_share"] = 100 * out["weight"] / total_weight if total_weight > 0 else np.nan
    out["status_rag"] = rag(out["sv_pp"].to_numpy(), out["actual_pct"].fillna(0).to_numpy(), cfg)
    return out.drop(columns=["_wp", "_wa"])


_AGG = dict(
    activities=("task_id", "size"),
    completed=("is_completed", "sum"),
    in_progress=("is_in_progress", "sum"),
    not_started=("is_not_started", "sum"),
    delayed=("delayed", "sum"),
    critical=("critical", "sum"),
    weight=("weight", "sum"),
    budget_units=("budget_units", "sum"),
    actual_units=("actual_units", "sum"),
    remain_units=("remain_units", "sum"),
    _wp=("_wp", "sum"),
    _wa=("_wa", "sum"),
)


def rollup(d: pd.DataFrame, by, cfg: Config) -> pd.DataFrame:
    if d.empty:
        return pd.DataFrame()
    x = d.assign(_wp=d.weight * d.planned_pct, _wa=d.weight * d.actual_pct)
    out = x.groupby(by, dropna=False, sort=True).agg(**_AGG).reset_index()
    return _finish_rollup(out, cfg, float(d.weight.sum()))


def kpis(d: pd.DataFrame, cfg: Config) -> dict:
    W = float(d.weight.sum())
    planned = float((d.weight * d.planned_pct).sum() / W) if W > 0 else np.nan
    actual = float((d.weight * d.actual_pct).sum() / W) if W > 0 else np.nan
    sv = actual - planned if W > 0 else np.nan
    return {
        "total": int(len(d)),
        "completed": int(d.is_completed.sum()),
        "in_progress": int(d.is_in_progress.sum()),
        "not_started": int(d.is_not_started.sum()),
        "planned_pct": planned,
        "actual_pct": actual,
        "sv_pp": sv,
        "spi": actual / planned if W > 0 and planned > 0 else np.nan,
        "delayed": int(d.delayed.sum()),
        "critical": int(d.critical.sum()),
        "near_critical": int(d.near_critical.sum()),
        "float_unknown": int((d.criticality == "Float unknown").sum()),
        "budget_units": float(d.budget_units.sum()),
        "actual_units": float(d.actual_units.sum()),
        "remain_units": float(d.remain_units.sum()),
        "weight_total": W,
        "rag": str(rag(np.array([sv]), np.array([actual if W > 0 else 0.0]), cfg)[0]),
    }


def code_rollup(d: pd.DataFrame, codes: pd.DataFrame, cfg: Config, code_type: str | None = None) -> pd.DataFrame:
    """Progress per activity-code value (an activity counts once under each type it carries)."""
    if d.empty or codes.empty:
        return pd.DataFrame()
    c = codes if code_type is None else codes[codes.code_type == code_type]
    frames = []
    for ctype, grp in c.groupby("code_type"):
        m = d.merge(grp[["task_id", "code_value"]], on="task_id", how="left")
        m["code_value"] = m["code_value"].fillna(NO_CODE)
        r = rollup(m, "code_value", cfg)
        r.insert(0, "code_type", ctype)
        frames.append(r)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def resource_rollup(d: pd.DataFrame, assign: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    if d.empty or assign.empty:
        return pd.DataFrame()
    m = assign.merge(
        d[["task_id", "planned_pct", "actual_pct", "delayed", "critical", "task_code"]], on="task_id", how="inner"
    )
    m["planned_units"] = m.budget_units * m.planned_pct / 100
    m["earned_units"] = m.budget_units * m.actual_pct / 100
    out = (
        m.groupby(["resource", "rsrc_type"], dropna=False)
        .agg(
            assignments=("task_id", "size"),
            activities=("task_id", "nunique"),
            budget_units=("budget_units", "sum"),
            actual_units=("actual_units", "sum"),
            remain_units=("remain_units", "sum"),
            planned_units=("planned_units", "sum"),
            earned_units=("earned_units", "sum"),
        )
        .reset_index()
    )
    b = out.budget_units.where(out.budget_units > 0)
    out["at_completion"] = out.actual_units + out.remain_units
    out["forecast_var"] = out.budget_units - out.at_completion
    out["planned_pct"] = 100 * out.planned_units / b
    out["actual_pct"] = 100 * out.earned_units / b
    out["sv_pp"] = out.actual_pct - out.planned_pct
    out["consumed_pct"] = 100 * out.actual_units / b
    out["status_rag"] = rag(out.sv_pp.to_numpy(), out.actual_pct.fillna(0).to_numpy(), cfg)
    return out.sort_values("budget_units", ascending=False).reset_index(drop=True)


# --------------------------------------------------------------------------- time phased
def _actual_window(d: pd.DataFrame, dd: pd.Timestamp):
    """Start/end of each activity's actual progress, reconstructed from actual dates."""
    done = d.status == "Completed"
    start = d.act_start.where(d.act_start.notna(), d.act_finish.where(done))
    end = d.act_finish.where(done & d.act_finish.notna(), pd.Timestamp(dd))
    end = end.where(end >= start, start)
    placeable = start.notna() & (d.actual_frac > 0)
    return _day(start), _day(end), placeable.to_numpy()


def _horizon(d: pd.DataFrame, dd: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
    cand = pd.concat(
        [d.ref_start, d.ref_finish, d.act_start, d.act_finish, d.forecast_finish, pd.Series([pd.Timestamp(dd)])]
    ).dropna()
    return cand.min().normalize(), cand.max().normalize()


def scurve(d: pd.DataFrame, data_date, max_points: int = 160) -> pd.DataFrame:
    """Cumulative planned % (from baseline/planned dates) and actual % reconstructed from actual dates."""
    W = float(d.weight.sum())
    if d.empty or W <= 0:
        return pd.DataFrame(columns=["date", "planned", "actual"])
    dd = pd.Timestamp(data_date).normalize()
    lo, hi = _horizon(d, dd)
    n = int(min(max((hi - lo).days + 1, 2), max_points))
    axis = pd.DatetimeIndex(sorted(set(pd.date_range(lo, hi, periods=n).normalize()) | {dd}))
    t_end = np.array([_day_of(x) + 1.0 for x in axis])
    w = d.weight.to_numpy()
    pf = np.nan_to_num(_frac(_day(d.ref_start), _day(d.ref_finish), t_end))
    planned = (w[:, None] * pf).sum(0) / W * 100
    a_s, a_e, ok = _actual_window(d, dd)
    af = np.nan_to_num(_frac(a_s, a_e, t_end)) * d.actual_frac.to_numpy()[:, None] * ok[:, None]
    actual = (w[:, None] * af).sum(0) / W * 100
    out = pd.DataFrame({"date": axis, "planned": planned, "actual": actual})
    out.loc[out.date > dd, "actual"] = np.nan
    return out


def monthly(d: pd.DataFrame, data_date) -> tuple[pd.DataFrame, dict]:
    """Month-by-month planned vs actual progress (% of total weight) plus start/finish counts."""
    W = float(d.weight.sum())
    if d.empty or W <= 0:
        return pd.DataFrame(), {}
    dd = pd.Timestamp(data_date).normalize()
    lo, hi = _horizon(d, dd)
    months = pd.date_range(lo.to_period("M").start_time, hi.to_period("M").start_time, freq="MS")
    bounds = months.append(pd.DatetimeIndex([months[-1] + pd.offsets.MonthBegin(1)]))
    t = np.array([_day_of(b) for b in bounds])  # month-start instants
    w = d.weight.to_numpy()
    pf = np.nan_to_num(_frac(_day(d.ref_start), _day(d.ref_finish), t))
    planned_cum = (w[:, None] * pf).sum(0) / W * 100
    a_s, a_e, ok = _actual_window(d, dd)
    af = np.nan_to_num(_frac(a_s, a_e, t)) * d.actual_frac.to_numpy()[:, None] * ok[:, None]
    actual_cum = (w[:, None] * af).sum(0) / W * 100

    out = pd.DataFrame({"month": months})
    out["planned_pct"] = np.diff(planned_cum)
    out["planned_cum"] = planned_cum[1:]
    out["actual_pct"] = np.diff(actual_cum)
    out["actual_cum"] = actual_cum[1:]
    future = out.month > dd
    out.loc[future, ["actual_pct", "actual_cum"]] = np.nan
    out["sv_cum"] = out.actual_cum - out.planned_cum
    out.loc[future, "sv_cum"] = np.nan

    def counts(series: pd.Series) -> pd.Series:
        p = series.dropna().dt.to_period("M").dt.start_time
        return p.value_counts().reindex(months, fill_value=0).to_numpy()

    out["planned_starts"] = counts(d.ref_start)
    out["actual_starts"] = counts(d.act_start)
    out["planned_finishes"] = counts(d.ref_finish)
    out["actual_finishes"] = counts(d.act_finish.where(d.is_completed))
    unalloc = float((d.weight * d.actual_pct)[~ok & (d.actual_frac > 0)].sum() / W)
    info = {"unallocated_actual_pct": unalloc, "unallocated_activities": int((~ok & (d.actual_frac > 0)).sum())}
    return out, info


# --------------------------------------------------------------------------- report tables
def _present_rollup(r: pd.DataFrame, key_cols: dict[str, str]) -> pd.DataFrame:
    if r.empty:
        return r
    cols = {
        **key_cols,
        "activities": "Activities",
        "completed": "Completed",
        "in_progress": "In Progress",
        "not_started": "Not Started",
        "weight": "Weight",
        "weight_share": "Weight %",
        "planned_pct": "Planned %",
        "actual_pct": "Actual %",
        "sv_pp": "Variance (pp)",
        "spi": "SPI",
        "delayed": "Delayed",
        "critical": "Critical",
        "budget_units": "Budget Units",
        "actual_units": "Actual Units",
        "status_rag": "Status",
    }
    return r[list(cols)].rename(columns=cols)


def activity_table(d: pd.DataFrame) -> pd.DataFrame:
    cols = {
        "task_code": "Activity ID",
        "task_name": "Activity Name",
        "wbs_l1": "WBS",
        "sub_wbs": "Sub-WBS",
        "status": "Status",
        "pct_type": "% Type",
        "ref_start": "Baseline/Planned Start",
        "ref_finish": "Baseline/Planned Finish",
        "act_start": "Actual Start",
        "act_finish": "Actual Finish",
        "forecast_finish": "Forecast/Actual Finish",
        "planned_pct": "Planned %",
        "actual_pct": "Actual %",
        "sv_pp": "Variance (pp)",
        "spi": "SPI",
        "start_slip_d": "Start Slip (d)",
        "finish_slip_d": "Finish Slip (d)",
        "tf_days": "Total Float (d)",
        "criticality": "Criticality",
        "status_rag": "Schedule Status",
        "delay_reason": "Delay Reason",
        "budget_units": "Budget Units",
        "actual_units": "Actual Units",
        "progress_basis": "Progress Basis",
    }
    return d[list(cols)].rename(columns=cols).reset_index(drop=True)


def build_reports(
    d: pd.DataFrame,
    assign: pd.DataFrame,
    codes: pd.DataFrame,
    cfg: Config,
    data_date,
    discipline_type: str | None = None,
    monthly_result: tuple[pd.DataFrame, dict] | None = None,
) -> dict[str, pd.DataFrame]:
    """All tabular reports (single source for the UI tables and the Excel export)."""
    reports: dict[str, pd.DataFrame] = {}
    k = kpis(d, cfg)

    reports["Overall Progress"] = pd.DataFrame(
        [
            ("Data date", pd.Timestamp(data_date).strftime("%d-%b-%Y")),
            ("Weighting basis", WEIGHT_LABELS[cfg.weight_basis]),
            ("Total weight", k["weight_total"]),
            ("Planned progress % (at data date)", k["planned_pct"]),
            ("Actual progress %", k["actual_pct"]),
            ("Schedule variance (pp)", k["sv_pp"]),
            ("Schedule performance index (SPI, progress-based)", k["spi"]),
            ("Overall status", k["rag"]),
            ("Total activities", k["total"]),
            ("Completed", k["completed"]),
            ("In progress", k["in_progress"]),
            ("Not started", k["not_started"]),
            ("Delayed activities", k["delayed"]),
            ("Critical activities (open, float <= %.0f d)" % cfg.critical_float_days, k["critical"]),
            ("Near-critical activities (open)", k["near_critical"]),
            ("Total budgeted resource units", k["budget_units"]),
            ("Actual resource units consumed", k["actual_units"]),
            ("Remaining resource units", k["remain_units"]),
        ],
        columns=["Metric", "Value"],
    )

    reports["WBS Progress"] = _present_rollup(rollup(d, "wbs_l1", cfg), {"wbs_l1": "WBS"})
    reports["Sub-WBS Progress"] = _present_rollup(rollup(d, ["wbs_l1", "sub_wbs"], cfg), {"wbs_l1": "WBS", "sub_wbs": "Sub-WBS"})

    cr = code_rollup(d, codes, cfg)
    reports["Activity Code Progress"] = _present_rollup(cr, {"code_type": "Code Type", "code_value": "Code Value"}) if not cr.empty else pd.DataFrame()
    if discipline_type and not cr.empty:
        dr = cr[cr.code_type == discipline_type]
        reports["Discipline Progress"] = _present_rollup(dr, {"code_type": "Code Type", "code_value": "Discipline"})
    else:
        reports["Discipline Progress"] = pd.DataFrame()

    rr = resource_rollup(d, assign, cfg)
    if not rr.empty:
        reports["Resource Analysis"] = rr.rename(
            columns={
                "resource": "Resource", "rsrc_type": "Type", "assignments": "Assignments", "activities": "Activities",
                "budget_units": "Budget Units", "actual_units": "Actual Units", "remain_units": "Remaining Units",
                "at_completion": "At Completion Units", "forecast_var": "Budget - At Completion",
                "planned_units": "Planned-to-date Units", "earned_units": "Earned Units",
                "planned_pct": "Planned %", "actual_pct": "Actual %", "sv_pp": "Variance (pp)",
                "consumed_pct": "Units Consumed %", "status_rag": "Status",
            }
        )
    else:
        reports["Resource Analysis"] = pd.DataFrame()

    st_rows = []
    W = float(d.weight.sum())
    for s in STATUS_ORDER:
        g = d[d.status == s]
        w = float(g.weight.sum())
        st_rows.append(
            {
                "Status": s,
                "Activities": len(g),
                "% of Activities": 100 * len(g) / len(d) if len(d) else np.nan,
                "Weight": w,
                "Weight %": 100 * w / W if W > 0 else np.nan,
                "Planned %": float((g.weight * g.planned_pct).sum() / w) if w > 0 else np.nan,
                "Actual %": float((g.weight * g.actual_pct).sum() / w) if w > 0 else np.nan,
                "Delayed": int(g.delayed.sum()),
                "Critical": int(g.critical.sum()),
            }
        )
    reports["Status Summary"] = pd.DataFrame(st_rows)

    open_ = d[d.delayed].copy()
    open_["_sort"] = open_.finish_slip_d.fillna(-1e9)
    reports["Delayed Activities"] = activity_table(open_.sort_values(["_sort", "sv_pp"], ascending=[False, True]).drop(columns="_sort"))
    crit = d[d.critical | d.near_critical].sort_values(["tf_days", "ref_finish"])
    reports["Critical Activities"] = activity_table(crit)

    m, _ = monthly_result if monthly_result is not None else monthly(d, data_date)
    if not m.empty:
        reports["Monthly Progress"] = m.rename(
            columns={
                "month": "Month", "planned_pct": "Planned % (month)", "planned_cum": "Planned % (cumulative)",
                "actual_pct": "Actual % (month)", "actual_cum": "Actual % (cumulative)",
                "sv_cum": "Cumulative Variance (pp)", "planned_starts": "Planned Starts",
                "actual_starts": "Actual Starts", "planned_finishes": "Planned Finishes",
                "actual_finishes": "Actual Finishes",
            }
        ).assign(Month=lambda x: x["Month"].dt.strftime("%b-%Y"))
    else:
        reports["Monthly Progress"] = pd.DataFrame()

    reports["Planned vs Actual Variance"] = activity_table(d.sort_values(["wbs_l1", "ref_start", "task_code"]))
    return reports
