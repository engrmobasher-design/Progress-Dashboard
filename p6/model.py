"""Typed project model built from the raw XER tables.

Nothing here modifies the source values; it only types, links and derives fields
(WBS hierarchy, activity codes, resource assignments, activity-level progress).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .xer import XerFile

STATUS_MAP = {"TK_NotStart": "Not Started", "TK_Active": "In Progress", "TK_Complete": "Completed"}
PCT_TYPE_MAP = {"CP_Phys": "Physical", "CP_Drtn": "Duration", "CP_Units": "Units"}
TASK_TYPE_MAP = {
    "TT_Task": "Task Dependent",
    "TT_Rsrc": "Resource Dependent",
    "TT_LOE": "Level of Effort",
    "TT_Mile": "Start Milestone",
    "TT_FinMile": "Finish Milestone",
    "TT_WBS": "WBS Summary",
}
RSRC_TYPE_MAP = {"RT_Labor": "Labor", "RT_Equip": "Nonlabor (Equipment)", "RT_Mat": "Material"}
DEFAULT_HOURS_PER_DAY = 8.0
NO_SUB_WBS = "(no sub-WBS)"

EXPECTED_FIELDS: dict[str, list[str]] = {
    "PROJECT": ["proj_id", "proj_short_name", "last_recalc_date"],
    "PROJWBS": ["wbs_id", "parent_wbs_id", "wbs_name", "proj_node_flag"],
    "TASK": [
        "task_id", "task_code", "task_name", "wbs_id", "task_type", "status_code",
        "complete_pct_type", "phys_complete_pct", "target_drtn_hr_cnt", "remain_drtn_hr_cnt",
        "target_start_date", "target_end_date", "act_start_date", "act_end_date",
        "early_start_date", "early_end_date", "total_float_hr_cnt", "clndr_id",
    ],
    "TASKRSRC": ["task_id", "rsrc_id", "target_qty", "act_reg_qty", "act_ot_qty", "remain_qty"],
    "RSRC": ["rsrc_id", "rsrc_name", "rsrc_type"],
    "ACTVTYPE": ["actv_code_type_id", "actv_code_type"],
    "ACTVCODE": ["actv_code_id", "actv_code_type_id", "short_name", "actv_code_name"],
    "TASKACTV": ["task_id", "actv_code_type_id", "actv_code_id"],
    "CALENDAR": ["clndr_id", "day_hr_cnt"],
}


# --------------------------------------------------------------------------- helpers
def _txt(df: pd.DataFrame, name: str) -> pd.Series:
    if name in df.columns:
        return df[name].astype(object).fillna("").astype(str).str.strip()
    return pd.Series("", index=df.index, dtype=object)


def _num(df: pd.DataFrame, name: str) -> pd.Series:
    s = _txt(df, name)
    return pd.to_numeric(s.where(s != ""), errors="coerce")


def _date(df: pd.DataFrame, name: str) -> pd.Series:
    s = _txt(df, name)
    return pd.to_datetime(s.where(s != ""), errors="coerce", format="ISO8601")


# --------------------------------------------------------------------------- containers
@dataclass
class ProjectData:
    proj_id: str
    info: dict
    acts: pd.DataFrame
    assign: pd.DataFrame
    codes: pd.DataFrame
    wbs: pd.DataFrame
    baseline_used: bool
    baseline_info: dict
    availability: pd.DataFrame
    notes: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- projects
def list_projects(xer: XerFile) -> pd.DataFrame:
    tasks, proj = xer.table("TASK"), xer.table("PROJECT")
    if tasks.empty or "proj_id" not in tasks:
        return pd.DataFrame(columns=["proj_id", "name", "data_date", "activities"])
    rows = []
    for pid, n in tasks.groupby("proj_id").size().items():
        name, dd = str(pid), None
        if not proj.empty and "proj_id" in proj:
            m = proj[proj.proj_id == pid]
            if not m.empty:
                name = _txt(m, "proj_short_name").iloc[0] or str(pid)
                dd = project_data_date(xer, str(pid))
        rows.append({"proj_id": str(pid), "name": name, "data_date": dd, "activities": int(n)})
    return pd.DataFrame(rows)


def project_data_date(xer: XerFile, proj_id: str) -> pd.Timestamp | None:
    p = xer.table("PROJECT")
    if p.empty or "proj_id" not in p:
        return None
    m = p[p.proj_id == proj_id]
    if m.empty:
        return None
    for col in ("last_recalc_date", "sum_data_date"):
        v = _date(m, col).dropna()
        if not v.empty:
            return v.iloc[0]
    return None


# --------------------------------------------------------------------------- WBS
def build_wbs(wbs_raw: pd.DataFrame) -> pd.DataFrame:
    cols = ["wbs_id", "wbs_name", "wbs_path", "depth", "wbs_l1", "sub_wbs"]
    if wbs_raw.empty or "wbs_id" not in wbs_raw:
        return pd.DataFrame(columns=cols)
    ids = _txt(wbs_raw, "wbs_id")
    names = _txt(wbs_raw, "wbs_name").where(lambda s: s != "", _txt(wbs_raw, "wbs_short_name"))
    parents = _txt(wbs_raw, "parent_wbs_id")
    name_of = dict(zip(ids, names))
    parent_of = dict(zip(ids, parents))
    out = []
    for wid in ids:
        chain, seen, cur = [], set(), wid
        while cur and cur in name_of and cur not in seen:
            seen.add(cur)
            chain.append(name_of[cur] or cur)
            cur = parent_of.get(cur, "")
        chain.reverse()  # root -> node
        l1 = chain[1] if len(chain) > 1 else chain[0]
        l2 = chain[2] if len(chain) > 2 else None
        out.append(
            {
                "wbs_id": wid,
                "wbs_name": name_of[wid],
                "wbs_path": " > ".join(chain),
                "depth": len(chain) - 1,
                "wbs_l1": l1,
                "sub_wbs": f"{l1} › {l2}" if l2 else f"{l1} › {NO_SUB_WBS}",
            }
        )
    return pd.DataFrame(out, columns=cols)


# --------------------------------------------------------------------------- loader
def load_project(
    xer: XerFile,
    proj_id: str,
    baseline: XerFile | None = None,
    baseline_proj_id: str | None = None,
) -> ProjectData:
    notes: list[str] = []
    tasks_all = xer.table("TASK")
    t = tasks_all[tasks_all["proj_id"] == proj_id].copy() if "proj_id" in tasks_all else tasks_all.copy()
    if t.empty:
        raise ValueError("The selected project has no activities.")
    t = t.reset_index(drop=True)

    # ---- project info
    proj = xer.table("PROJECT")
    info = {"proj_id": proj_id, "name": proj_id, "data_date": project_data_date(xer, proj_id)}
    if not proj.empty and "proj_id" in proj:
        m = proj[proj.proj_id == proj_id]
        if not m.empty:
            info["name"] = _txt(m, "proj_short_name").iloc[0] or proj_id
            info["plan_start"] = _date(m, "plan_start_date").iloc[0]
            info["scheduled_finish"] = _date(m, "scd_end_date").iloc[0]
    info["export_version"] = xer.meta.get("version", "")
    info["export_date"] = xer.meta.get("export_date", "")

    # ---- WBS
    wbs = build_wbs(xer.table("PROJWBS")[lambda x: x["proj_id"] == proj_id] if "proj_id" in xer.table("PROJWBS") else xer.table("PROJWBS"))

    # ---- calendars -> hours per day
    cal = xer.table("CALENDAR")
    hpd = pd.Series(np.nan, index=t.index)
    if not cal.empty and {"clndr_id", "day_hr_cnt"} <= set(cal.columns):
        mapping = dict(zip(_txt(cal, "clndr_id"), _num(cal, "day_hr_cnt")))
        hpd = _txt(t, "clndr_id").map(mapping)
    hpd = hpd.where(hpd > 0)
    hours_assumed = hpd.isna()
    hpd = hpd.fillna(DEFAULT_HOURS_PER_DAY)

    a = pd.DataFrame(index=t.index)
    a["proj_id"] = proj_id
    a["task_id"] = _txt(t, "task_id")
    a["task_code"] = _txt(t, "task_code")
    a["task_name"] = _txt(t, "task_name")
    a["wbs_id"] = _txt(t, "wbs_id")
    a = a.merge(
        wbs[["wbs_id", "wbs_path", "wbs_l1", "sub_wbs"]].drop_duplicates("wbs_id"), on="wbs_id", how="left"
    )
    a["wbs_path"] = a["wbs_path"].fillna("(WBS missing)")
    a["wbs_l1"] = a["wbs_l1"].fillna("(WBS missing)")
    a["sub_wbs"] = a["sub_wbs"].fillna("(WBS missing)")
    a["task_type_code"] = _txt(t, "task_type")
    a["task_type"] = a["task_type_code"].map(TASK_TYPE_MAP).fillna(a["task_type_code"])
    a["clndr_id"] = _txt(t, "clndr_id")
    a["hours_assumed"] = hours_assumed.to_numpy()

    status_raw = _txt(t, "status_code")
    a["status"] = status_raw.map(STATUS_MAP)
    a["act_start"] = _date(t, "act_start_date")
    a["act_finish"] = _date(t, "act_end_date")
    inferred = np.select(
        [a.act_finish.notna(), a.act_start.notna()], ["Completed", "In Progress"], default="Not Started"
    )
    a["status_inferred"] = a["status"].isna()
    a["status"] = a["status"].fillna(pd.Series(inferred, index=a.index))

    a["pct_type_code"] = _txt(t, "complete_pct_type")
    a["pct_type"] = a["pct_type_code"].map(PCT_TYPE_MAP).fillna("Unspecified")
    a["phys_pct"] = _num(t, "phys_complete_pct")
    a["orig_dur_d"] = _num(t, "target_drtn_hr_cnt") / hpd
    a["rem_dur_d"] = _num(t, "remain_drtn_hr_cnt") / hpd
    a["tf_days"] = _num(t, "total_float_hr_cnt") / hpd
    a["ff_days"] = _num(t, "free_float_hr_cnt") / hpd

    a["plan_start"] = _date(t, "target_start_date")
    a["plan_finish"] = _date(t, "target_end_date")
    a["early_start"] = _date(t, "early_start_date")
    a["early_finish"] = _date(t, "early_end_date")
    a["restart"] = _date(t, "restart_date")
    a["reend"] = _date(t, "reend_date")

    # ---- baseline (optional separate XER) - matched on user-visible Activity ID
    a["bl_start"] = pd.NaT
    a["bl_finish"] = pd.NaT
    baseline_used, baseline_info = False, {}
    if baseline is not None:
        bt_all = baseline.table("TASK")
        bt = bt_all[bt_all["proj_id"] == baseline_proj_id] if baseline_proj_id and "proj_id" in bt_all else bt_all
        if not bt.empty:
            b = pd.DataFrame(
                {
                    "task_code": _txt(bt, "task_code"),
                    "bl_start": _date(bt, "target_start_date"),
                    "bl_finish": _date(bt, "target_end_date"),
                }
            ).drop_duplicates("task_code")
            a = a.drop(columns=["bl_start", "bl_finish"]).merge(b, on="task_code", how="left")
            matched = int(a.bl_finish.notna().sum())
            baseline_used = matched > 0
            bl_list = list_projects(baseline)
            bl_name = bl_list.loc[bl_list.proj_id == baseline_proj_id, "name"]
            baseline_info = {
                "matched": matched,
                "total": len(a),
                "name": bl_name.iloc[0] if len(bl_name) else "",
            }
            if matched < len(a):
                notes.append(
                    f"Baseline XER matched {matched:,} of {len(a):,} activities by Activity ID; "
                    "unmatched activities use the planned (target) dates of the updated file."
                )
    a["ref_start"] = a["bl_start"].where(a["bl_start"].notna(), a["plan_start"])
    a["ref_finish"] = a["bl_finish"].where(a["bl_finish"].notna(), a["plan_finish"])
    a["ref_src"] = np.where(a["bl_finish"].notna(), "Baseline XER", "Planned (target) dates")

    # forecast dates (P6 early dates / remaining early dates for open work)
    done = a.status == "Completed"
    started = a.status != "Not Started"
    a["forecast_start"] = a.act_start.where(started & a.act_start.notna(), a.early_start.where(a.early_start.notna(), a.restart))
    open_fin = a.early_finish.where(a.early_finish.notna(), a.reend)
    a["forecast_finish"] = a.act_finish.where(done & a.act_finish.notna(), open_fin)

    # ---- assignments
    assign = _build_assignments(xer, a)

    # ---- codes
    codes = _build_codes(xer, a)

    # ---- activity-level actual progress (0-1) using the P6 % complete type
    a = _activity_progress(a, assign)

    availability = _availability(xer, tasks_all, proj_id)
    return ProjectData(
        proj_id=proj_id,
        info=info,
        acts=a,
        assign=assign,
        codes=codes,
        wbs=wbs,
        baseline_used=baseline_used,
        baseline_info=baseline_info,
        availability=availability,
        notes=notes,
    )


def _build_assignments(xer: XerFile, a: pd.DataFrame) -> pd.DataFrame:
    cols = [
        "task_id", "rsrc_id", "resource", "rsrc_type", "budget_units", "actual_units", "remain_units",
    ]
    r = xer.table("TASKRSRC")
    if r.empty or "task_id" not in r:
        return pd.DataFrame(columns=cols)
    r = r[_txt(r, "task_id").isin(set(a.task_id))].copy()
    if r.empty:
        return pd.DataFrame(columns=cols)
    out = pd.DataFrame(index=r.index)
    out["task_id"] = _txt(r, "task_id")
    out["rsrc_id"] = _txt(r, "rsrc_id")
    out["role_id"] = _txt(r, "role_id")
    out["budget_units"] = _num(r, "target_qty").fillna(0).clip(lower=0)
    out["actual_units"] = (_num(r, "act_reg_qty").fillna(0) + _num(r, "act_ot_qty").fillna(0)).clip(lower=0)
    out["remain_units"] = _num(r, "remain_qty").fillna(0).clip(lower=0)

    rs = xer.table("RSRC")
    rname, rtype = {}, {}
    if not rs.empty and "rsrc_id" in rs:
        nm = _txt(rs, "rsrc_name").where(lambda s: s != "", _txt(rs, "rsrc_short_name"))
        rname = dict(zip(_txt(rs, "rsrc_id"), nm))
        rtype = dict(zip(_txt(rs, "rsrc_id"), _txt(rs, "rsrc_type")))
    roles = xer.table("ROLES")
    role_name = dict(zip(_txt(roles, "role_id"), _txt(roles, "role_name"))) if not roles.empty and "role_id" in roles else {}
    resource = out.rsrc_id.map(rname)
    resource = resource.where(resource.notna() & (resource != ""), out.role_id.map(role_name))
    out["resource"] = resource.where(resource.notna() & (resource != ""), "(Unnamed / unassigned resource)")
    out["rsrc_type"] = out.rsrc_id.map(rtype).map(RSRC_TYPE_MAP).fillna("Unspecified")
    return out[cols].reset_index(drop=True)


def _build_codes(xer: XerFile, a: pd.DataFrame) -> pd.DataFrame:
    cols = ["task_id", "code_type", "code_value"]
    links, vals, types = xer.table("TASKACTV"), xer.table("ACTVCODE"), xer.table("ACTVTYPE")
    if links.empty or vals.empty or "actv_code_id" not in links or "actv_code_id" not in vals:
        return pd.DataFrame(columns=cols)
    links = links[_txt(links, "task_id").isin(set(a.task_id))]
    if links.empty:
        return pd.DataFrame(columns=cols)
    out = pd.DataFrame(
        {
            "task_id": _txt(links, "task_id"),
            "actv_code_id": _txt(links, "actv_code_id"),
            "actv_code_type_id": _txt(links, "actv_code_type_id"),
        }
    )
    short = dict(zip(_txt(vals, "actv_code_id"), _txt(vals, "short_name")))
    desc = dict(zip(_txt(vals, "actv_code_id"), _txt(vals, "actv_code_name")))
    s, n = out.actv_code_id.map(short).fillna(""), out.actv_code_id.map(desc).fillna("")
    out["code_value"] = np.where((n != "") & (n != s) & (s != ""), s + " – " + n, np.where(s != "", s, np.where(n != "", n, "(unnamed value)")))
    type_ids = out.actv_code_type_id.where(out.actv_code_type_id != "", out.actv_code_id.map(dict(zip(_txt(vals, "actv_code_id"), _txt(vals, "actv_code_type_id")))))
    tname = {}
    if not types.empty and "actv_code_type_id" in types:
        tname = dict(zip(_txt(types, "actv_code_type_id"), _txt(types, "actv_code_type")))
    out["code_type"] = type_ids.map(tname).fillna("Activity Code " + type_ids.astype(str))
    return out[cols].drop_duplicates().reset_index(drop=True)


def _activity_progress(a: pd.DataFrame, assign: pd.DataFrame) -> pd.DataFrame:
    """Actual progress per activity (0-1), following each activity's own P6 % complete type."""
    a = a.copy()
    orig = a.orig_dur_d
    dur_frac = (1 - a.rem_dur_d / orig.where(orig > 0)).clip(0, 1)
    a["dur_pct"] = dur_frac * 100

    if not assign.empty:
        g = assign.groupby("task_id")[["actual_units", "remain_units"]].sum()
        act_u = a.task_id.map(g["actual_units"])
        rem_u = a.task_id.map(g["remain_units"])
        total = act_u + rem_u
        units_frac = (act_u / total.where(total > 0)).clip(0, 1)
    else:
        units_frac = pd.Series(np.nan, index=a.index)
    a["units_pct"] = units_frac * 100
    phys_frac = (a.phys_pct / 100).clip(0, 1)

    primary = pd.Series(
        np.select(
            [a.pct_type == "Physical", a.pct_type == "Duration", a.pct_type == "Units"],
            [phys_frac, dur_frac, units_frac],
            default=np.nan,
        ),
        index=a.index,
    )
    frac = pd.Series(np.nan, index=a.index)
    basis = pd.Series("", index=a.index, dtype=object)

    done, notst, prog = a.status == "Completed", a.status == "Not Started", a.status == "In Progress"
    frac[done], basis[done] = 1.0, "Status: Completed (100%)"
    frac[notst], basis[notst] = 0.0, "Status: Not Started (0%)"

    use = prog & primary.notna()
    frac[use] = primary[use]
    basis[use] = a.pct_type[use] + " % complete (P6 type)"
    for label, series in (("Duration", dur_frac), ("Units", units_frac), ("Physical", phys_frac)):
        miss = prog & frac.isna() & series.notna()
        frac[miss] = series[miss]
        basis[miss] = label + " % complete (fallback: P6 type value unavailable)"
    unresolved = frac.isna()
    frac[unresolved] = 0.0
    basis[unresolved] = "Unavailable (treated as 0%)"
    a["actual_frac"] = frac.clip(0, 1)
    a["progress_basis"] = basis
    return a


def _availability(xer: XerFile, tasks_all: pd.DataFrame, proj_id: str) -> pd.DataFrame:
    rows = []
    for table, fields in EXPECTED_FIELDS.items():
        df = xer.table(table)
        if table == "TASK" and "proj_id" in df:
            df = df[df["proj_id"] == proj_id]
        for f in fields:
            present = f in df.columns
            filled = int((df[f].astype(str).str.strip() != "").sum()) if present and not df.empty else 0
            rows.append(
                {
                    "Table": table,
                    "Field": f,
                    "In file": "Yes" if present else "NO",
                    "Populated": filled,
                    "Rows": len(df),
                    "Populated %": round(100 * filled / len(df), 1) if present and len(df) else 0.0,
                }
            )
    return pd.DataFrame(rows)
