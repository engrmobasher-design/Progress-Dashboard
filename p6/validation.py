"""Data-quality checks on the loaded project. Nothing is corrected; issues are only reported."""
from __future__ import annotations

import pandas as pd

from .model import ProjectData

SEV_ORDER = {"High": 0, "Medium": 1, "Low": 2, "Info": 3}


def _sample(series: pd.Series, n: int = 6) -> str:
    vals = [str(v) for v in series.dropna().astype(str).unique()[:n]]
    extra = series.nunique() - len(vals)
    return ", ".join(vals) + (f" … (+{extra} more)" if extra > 0 else "")


def validate(pdata: ProjectData, data_date: pd.Timestamp | None, has_baseline_file: bool) -> pd.DataFrame:
    a, asg, codes = pdata.acts, pdata.assign, pdata.codes
    issues: list[dict] = []

    def add(check: str, severity: str, mask_or_count, detail: str = "", ids: pd.Series | None = None):
        count = int(mask_or_count.sum()) if hasattr(mask_or_count, "sum") else int(mask_or_count)
        if count == 0:
            return
        sample = _sample(ids[mask_or_count]) if ids is not None and hasattr(mask_or_count, "sum") else ""
        issues.append({"Severity": severity, "Check": check, "Count": count, "Detail": detail, "Examples (Activity ID)": sample})

    ids = a.task_code
    dd = pd.Timestamp(data_date) if data_date is not None else None

    # --- identity / structure
    add("Duplicate Activity IDs", "High", a.task_code.duplicated(keep=False) & (a.task_code != ""), "Activity ID must be unique per project.", ids)
    add("Missing Activity ID or name", "High", (a.task_code == "") | (a.task_name == ""), ids=ids)
    add("Activity WBS not found in WBS table", "High", a.wbs_path.eq("(WBS missing)"), "Roll-ups show these under '(WBS missing)'.", ids)
    add("Activity status inferred from actual dates", "Medium", a.status_inferred, "status_code was blank/unknown.", ids)

    # --- resources & codes
    with_res = set(asg.task_id) if not asg.empty else set()
    no_res = ~a.task_id.isin(with_res)
    add("Activities without resource assignment", "Medium", no_res, "Weight is 0 under the 'Budgeted units' basis.", ids)
    if not asg.empty:
        zero = asg.groupby("task_id").budget_units.sum()
        add("Activities whose assigned budget units are zero", "Medium", a.task_id.isin(zero[zero <= 0].index), ids=ids)
        add("Assignments without a resource/role name", "Low", asg.resource.eq("(Unnamed / unassigned resource)").sum())
        if asg.rsrc_type.nunique() > 1:
            add("Mixed resource unit types (Labor / Nonlabor / Material)", "Info",
                asg.rsrc_type.nunique(), "Units are not directly additive across types; filter by Resource type for like-for-like %.")
    if codes.empty:
        add("No activity-code assignments found in file", "Medium", 1, "Code / discipline analysis unavailable.")
    else:
        have_all = set(codes.task_id)
        for ctype in sorted(codes.code_type.unique()):
            has = a.task_id.isin(set(codes.loc[codes.code_type == ctype, "task_id"]))
            add(f"Activities missing code type '{ctype}'", "Low", ~has, "Shown as '(no code assigned)'.", ids)
        add("Activities with no activity code at all", "Medium", ~a.task_id.isin(have_all), ids=ids)

    # --- dates
    add("Missing baseline/planned start or finish", "High", a.ref_start.isna() | a.ref_finish.isna(),
        "Planned % treated as 0 for these activities.", ids)
    add("Planned finish before planned start", "High", a.ref_finish < a.ref_start, ids=ids)
    add("Started/completed without Actual Start", "High", (a.status != "Not Started") & a.act_start.isna(), "Excluded from reconstructed S-curve/monthly actuals.", ids)
    add("Completed without Actual Finish", "High", (a.status == "Completed") & a.act_finish.isna(), ids=ids)
    add("Actual Finish before Actual Start", "High", a.act_finish < a.act_start, ids=ids)
    add("Not Started but has actual dates", "Medium", (a.status == "Not Started") & (a.act_start.notna() | a.act_finish.notna()), ids=ids)
    add("In Progress but has Actual Finish", "Medium", (a.status == "In Progress") & a.act_finish.notna(), ids=ids)
    if dd is not None:
        add("Actual dates later than the data date", "Medium", (a.act_start > dd + pd.Timedelta(1, "D")) | (a.act_finish > dd + pd.Timedelta(1, "D")), ids=ids)
    add("Open activity without forecast (early) finish", "Medium", (a.status != "Completed") & a.forecast_finish.isna(), "Finish-variance cannot be computed.", ids)

    # --- progress
    prog = a.status == "In Progress"
    add("Physical % type but no Physical % value", "Medium", prog & (a.pct_type == "Physical") & a.phys_pct.isna(), "Fallback basis used (see progress basis).", ids)
    add("Physical % outside 0–100", "High", a.phys_pct.notna() & ((a.phys_pct < 0) | (a.phys_pct > 100)), "Values are clipped to 0–100 for calculation.", ids)
    add("Completed but remaining duration > 0", "Low", (a.status == "Completed") & (a.rem_dur_d > 0), ids=ids)
    add("In Progress with 0% progress", "Low", prog & (a.actual_frac <= 0), ids=ids)
    add("Progress could not be resolved (treated as 0%)", "High", a.progress_basis.eq("Unavailable (treated as 0%)"), ids=ids)
    add("Progress taken from a fallback % complete type", "Info", a.progress_basis.str.contains("fallback"), ids=ids)
    add("Float (total float) missing", "Medium", (a.status != "Completed") & a.tf_days.isna(), "Criticality unknown for these.", ids)
    add("Calendar hours/day not found - 8 h/day assumed", "Info", a.hours_assumed, "Affects duration & float conversion only.", ids)
    add("Original duration is zero (milestones / LOE)", "Info", a.orig_dur_d.fillna(0) <= 0, ids=ids)

    # --- project level
    if dd is None:
        issues.append({"Severity": "High", "Check": "Data date not found in PROJECT table", "Count": 1,
                       "Detail": "Select the status date manually in the sidebar.", "Examples (Activity ID)": ""})
    if not pdata.baseline_used:
        msg = ("A baseline XER was uploaded but nothing matched on Activity ID." if has_baseline_file
               else "No separate baseline file: the planned (target) start/finish of the updated file is the planned reference.")
        issues.append({"Severity": "Info" if not has_baseline_file else "High", "Check": "Baseline source", "Count": 1,
                       "Detail": msg, "Examples (Activity ID)": ""})
    for n in pdata.notes:
        issues.append({"Severity": "Info", "Check": "Note", "Count": 1, "Detail": n, "Examples (Activity ID)": ""})

    df = pd.DataFrame(issues, columns=["Severity", "Check", "Count", "Detail", "Examples (Activity ID)"])
    if not df.empty:
        df = df.sort_values("Severity", key=lambda s: s.map(SEV_ORDER), kind="stable").reset_index(drop=True)
    return df
