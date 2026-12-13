import io

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

from p6.calc import Config, Filters, analyse, apply_filters, build_reports, kpis, monthly, rollup, scurve
from p6.demo import DATA_DATE, generate_demo_xer
from p6.export import build_workbook
from p6.model import load_project
from p6.validation import validate
from p6.xer import XerError, read_xer


@pytest.fixture(scope="module")
def xer():
    return read_xer(generate_demo_xer())


@pytest.fixture(scope="module")
def pdata(xer):
    return load_project(xer, "100")


def test_reader_rejects_garbage():
    with pytest.raises(XerError):
        read_xer(b"hello world")
    with pytest.raises(XerError):
        read_xer(b"")


def test_overall_progress_is_weighted_not_simple_average(pdata):
    cfg = Config()
    d = analyse(pdata.acts, pdata.assign, DATA_DATE, cfg)
    k = kpis(d, cfg)
    manual = (d.budget_units * d.actual_frac).sum() / d.budget_units.sum() * 100
    assert k["actual_pct"] == pytest.approx(manual)
    assert abs(k["actual_pct"] - d.actual_pct.mean()) > 0.01  # differs from a simple mean


def test_rollups_reconcile_to_overall(pdata):
    cfg = Config()
    d = analyse(pdata.acts, pdata.assign, DATA_DATE, cfg)
    k = kpis(d, cfg)
    for by in ("wbs_l1", ["wbs_l1", "sub_wbs"]):
        r = rollup(d, by, cfg)
        assert r.activities.sum() == len(d)
        assert (r.actual_pct * r.weight).sum() / r.weight.sum() == pytest.approx(k["actual_pct"])
        assert (r.planned_pct * r.weight).sum() / r.weight.sum() == pytest.approx(k["planned_pct"])


@pytest.mark.parametrize("basis", ["units", "duration", "count"])
def test_all_weight_bases(pdata, basis):
    cfg = Config(weight_basis=basis)
    d = analyse(pdata.acts, pdata.assign, DATA_DATE, cfg)
    k = kpis(d, cfg)
    assert 0 <= k["actual_pct"] <= 100 and 0 <= k["planned_pct"] <= 100
    assert k["completed"] + k["in_progress"] + k["not_started"] == k["total"]


def test_planned_is_100_after_all_planned_finish_and_0_before_start(pdata):
    cfg = Config()
    late = analyse(pdata.acts, pdata.assign, pd.Timestamp("2030-01-01"), cfg)
    early = analyse(pdata.acts, pdata.assign, pd.Timestamp("2000-01-01"), cfg)
    assert kpis(late, cfg)["planned_pct"] == pytest.approx(100)
    assert kpis(early, cfg)["planned_pct"] == pytest.approx(0)


def test_scurve_and_monthly_consistent(pdata):
    cfg = Config()
    d = analyse(pdata.acts, pdata.assign, DATA_DATE, cfg)
    sc, (m, info) = scurve(d, DATA_DATE), monthly(d, DATA_DATE)
    k = kpis(d, cfg)
    assert sc.planned.iloc[-1] == pytest.approx(100)
    assert sc.planned.is_monotonic_increasing
    at_dd = sc[sc.date == pd.Timestamp(DATA_DATE).normalize()].iloc[0]
    assert at_dd.planned == pytest.approx(k["planned_pct"], abs=1e-6)
    assert at_dd.actual == pytest.approx(k["actual_pct"] - info["unallocated_actual_pct"], abs=1e-6)
    assert m.planned_cum.iloc[-1] == pytest.approx(100)
    assert m.planned_pct.sum() == pytest.approx(100)


def test_filters_and_resource_weighting(pdata):
    cfg = Config()
    a, asg = apply_filters(pdata, Filters(wbs=["Civil"]))
    assert set(a.wbs_l1) == {"Civil"} and set(asg.task_id) <= set(a.task_id)
    a2, asg2 = apply_filters(pdata, Filters(resources=["Electrician"]))
    assert set(asg2.resource) == {"Electrician"} and set(a2.task_id) == set(asg2.task_id)
    d2 = analyse(a2, asg2, DATA_DATE, cfg)
    assert d2.budget_units.sum() == pytest.approx(asg2.budget_units.sum())
    a3, _ = apply_filters(pdata, Filters(statuses=["Completed"]))
    assert (a3.status == "Completed").all()
    a4, _ = apply_filters(pdata, Filters(period=(pd.Timestamp("2025-02-01"), pd.Timestamp("2025-02-28"))))
    assert 0 < len(a4) < len(pdata.acts)


def test_delay_and_critical_flags(pdata):
    cfg = Config()
    d = analyse(pdata.acts, pdata.assign, DATA_DATE, cfg)
    assert not d[d.critical].is_completed.any()
    assert (d[d.critical].tf_days <= 0).all()
    assert (d[d.near_critical].tf_days > 0).all()
    assert d[d.late_finish].finish_slip_d.gt(0).all()
    assert (d.delayed == (d.behind | d.late_start | d.late_finish | d.overdue)).all()


def test_validation_reports_known_gaps(pdata):
    v = validate(pdata, DATA_DATE, False)
    checks = " | ".join(v.Check)
    assert "without resource assignment" in checks
    assert "Baseline source" in checks


def test_baseline_xer_overrides_planned_dates(xer):
    base = read_xer(generate_demo_xer())
    base.tables["TASK"]["target_end_date"] = (pd.to_datetime(base.tables["TASK"]["target_end_date"]) - pd.Timedelta(30, "D")).dt.strftime("%Y-%m-%d %H:%M")
    p = load_project(xer, "100", base, "100")
    assert p.baseline_used
    assert (p.acts.bl_finish < p.acts.plan_finish).all()
    assert (p.acts.ref_src == "Baseline XER").all()


def test_excel_export_roundtrip(pdata):
    cfg = Config()
    d = analyse(pdata.acts, pdata.assign, DATA_DATE, cfg)
    rep = build_reports(d, pdata.assign, pdata.codes, cfg, DATA_DATE, "Discipline")
    blob = build_workbook(rep, {"Project": "demo"}, validate(pdata, DATA_DATE, False))
    wb = load_workbook(io.BytesIO(blob))
    for sheet in ("Cover", "Overall Progress", "WBS Progress", "Resource Analysis", "Delayed Activities", "Monthly Progress", "Methodology"):
        assert sheet in wb.sheetnames
    assert wb["WBS Progress"].max_row == len(rep["WBS Progress"]) + 1


def test_same_code_type_values_are_unioned_and_diagnostics(pdata):
    from p6.calc import explain_filters

    vals = sorted(pdata.codes[pdata.codes.code_type == "Discipline"].code_value.unique())[:2]
    a1, _ = apply_filters(pdata, Filters(code_type="Discipline", code_values=vals[:1], disc_type="Discipline", disc_values=vals[1:]))
    a_both, _ = apply_filters(pdata, Filters(code_type="Discipline", code_values=vals))
    assert len(a1) == len(a_both) > 0
    f = Filters(wbs=["Civil"], statuses=["Not Started"], code_type="Discipline", code_values=vals[1:])
    assert all(n >= 0 for _, n in explain_filters(pdata, f))
