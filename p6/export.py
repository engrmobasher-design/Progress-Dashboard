"""Excel report export with formatting and a methodology sheet."""
from __future__ import annotations

import io
from datetime import datetime

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

HEADER_FILL = PatternFill("solid", fgColor="1F3A5F")
HEADER_FONT = Font(bold=True, color="FFFFFF")
THIN = Side(style="thin", color="D0D7E2")
RED, AMBER, GREEN = (PatternFill("solid", fgColor=c) for c in ("F8CBCB", "FFE8B3", "CDEBD5"))

METHODOLOGY = [
    ("Activity actual progress", "Completed = 100%; Not Started = 0%; In Progress = the activity's own P6 '% Complete Type': Physical -> Physical % Complete; Duration -> (Original - Remaining)/Original duration; Units -> Actual units/(Actual + Remaining units). If the type's value is unavailable, the next available metric is used and flagged in 'Progress Basis'."),
    ("Activity planned progress", "Linear distribution between Baseline (or planned/target) Start and Finish, at calendar-day granularity, inclusive of start and finish day: clip((DataDate_end - Start)/(Finish_end - Start), 0, 1)."),
    ("Weight", "Selected basis: Budgeted resource units (sum of target_qty of the activity's assignments), Original duration (days) or equal weight (count). Activities with weight 0 do not influence weighted results."),
    ("Weighted progress (any group)", "Sum(weight_i x progress_i) / Sum(weight_i). A simple average of activity percentages is never used."),
    ("Schedule variance (pp)", "Actual % - Planned %, in percentage points. SPI (progress-based) = Actual % / Planned %."),
    ("Status (RAG)", "Ahead: variance >= +tolerance; On Track: within +/- tolerance; Watch: below -tolerance down to -behind threshold; Behind: below -behind threshold; Complete: 100%."),
    ("Delayed activity", "Open activity behind by more than the tolerance, OR started later than baseline, OR not started past its planned start, OR planned finish passed without completion, OR forecast/actual finish later than baseline finish. Completed activities count only if they finished later than baseline."),
    ("Critical / near-critical", "Open activities whose Total Float (hours / calendar hours-per-day) is <= the critical threshold (default 0 d) / above it and <= the near-critical threshold (default 10 d). Based on stored total float, not a recalculated longest path."),
    ("Resource analysis", "Planned-to-date units = budget x activity planned %; Earned units = budget x activity actual %; Units consumed % = actual units / budget units. Units of different resource types (labor hours, equipment, material quantities) are not directly comparable."),
    ("Monthly progress & S-curve", "Planned: cumulative weighted planned progress from baseline dates. Actual: RECONSTRUCTED from actual start/finish dates (linear between actual start and finish/data date) because a single XER holds no progress history. Activities with progress but no actual start cannot be placed in time and are reported separately."),
    ("Baseline", "If a baseline XER is supplied, baseline dates are matched on Activity ID. Otherwise the target (planned) dates of the updated file are used and are NOT a frozen baseline."),
]


def _style_sheet(ws, df: pd.DataFrame) -> None:
    ws.freeze_panes = "A2"
    for c in ws[1]:
        c.fill, c.font = HEADER_FILL, HEADER_FONT
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 32
    for i, col in enumerate(df.columns, start=1):
        letter = get_column_letter(i)
        series = df[col]
        width = max([len(str(col))] + [len(str(v)) for v in series.head(300).tolist()]) + 2
        ws.column_dimensions[letter].width = min(max(width, 9), 60)
        lower = str(col).lower()
        is_pct = "%" in str(col) or "(pp)" in lower or lower == "spi"
        for cell in ws[letter][1:]:
            cell.border = Border(bottom=THIN)
            if isinstance(cell.value, datetime):
                cell.number_format = "dd-mmm-yyyy"
            elif isinstance(cell.value, float):
                cell.number_format = "0.00" if (is_pct or "(d)" in lower) else "#,##0.0"
    ws.auto_filter.ref = ws.dimensions
    n = ws.max_row
    if n < 2:
        return
    for i, col in enumerate(df.columns, start=1):
        letter, rng = get_column_letter(i), f"{get_column_letter(i)}2:{get_column_letter(i)}{n}"
        name = str(col)
        if "Variance (pp)" in name or name == "Cumulative Variance (pp)":
            ws.conditional_formatting.add(rng, CellIsRule(operator="lessThan", formula=["-5"], fill=RED))
            ws.conditional_formatting.add(rng, CellIsRule(operator="between", formula=["-5", "-1"], fill=AMBER))
            ws.conditional_formatting.add(rng, CellIsRule(operator="greaterThan", formula=["1"], fill=GREEN))
        elif name in ("Status", "Schedule Status"):
            for text, fill in (("Behind", RED), ("Watch", AMBER), ("Complete", GREEN), ("On Track", GREEN), ("Ahead", GREEN)):
                ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{letter}2="{text}"'], fill=fill))
        elif name == "Criticality":
            ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{letter}2="Critical"'], fill=RED))
            ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{letter}2="Near-critical"'], fill=AMBER))


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for c in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[c]):
            out[c] = out[c].astype(object).where(out[c].notna(), None)
        elif out[c].dtype == bool:
            out[c] = out[c].map({True: "Yes", False: "No"})
        elif pd.api.types.is_float_dtype(out[c]):
            out[c] = out[c].replace([np.inf, -np.inf], np.nan).round(4)
            out[c] = out[c].astype(object).where(out[c].notna(), None)
    return out


def build_workbook(reports: dict[str, pd.DataFrame], header: dict[str, str], validation: pd.DataFrame | None = None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Cover"
    ws["A1"] = "Project Progress Report"
    ws["A1"].font = Font(bold=True, size=16, color="1F3A5F")
    for i, (k, v) in enumerate(header.items(), start=3):
        ws.cell(i, 1, k).font = Font(bold=True)
        ws.cell(i, 2, v)
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 70

    sheets = dict(reports)
    if validation is not None and not validation.empty:
        sheets["Data Validation"] = validation
    for name, df in sheets.items():
        if df is None or df.empty:
            continue
        sheet = wb.create_sheet(name[:31])
        clean = _clean(df)
        sheet.append(list(clean.columns))
        for row in clean.itertuples(index=False):
            sheet.append(list(row))
        _style_sheet(sheet, clean)

    m = wb.create_sheet("Methodology")
    m.append(["Topic", "Formula / rule"])
    for row in METHODOLOGY:
        m.append(list(row))
    for c in m[1]:
        c.fill, c.font = HEADER_FILL, HEADER_FONT
    m.column_dimensions["A"].width = 30
    m.column_dimensions["B"].width = 130
    for r in m.iter_rows(min_row=2):
        for c in r:
            c.alignment = Alignment(wrap_text=True, vertical="top")

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
