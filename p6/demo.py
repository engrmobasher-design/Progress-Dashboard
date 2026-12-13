"""Synthetic demo schedule (XER text) for trying the dashboard and for automated tests.

THIS IS NOT REAL PROJECT DATA. It exists only so the UI can be exercised without a client file.
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta

DATA_DATE = datetime(2025, 6, 27, 17, 0)
PROJ_START = datetime(2025, 1, 6, 8, 0)
FMT = "%Y-%m-%d %H:%M"


def _f(d: datetime | None) -> str:
    return d.strftime(FMT) if d else ""


def _write(tables: dict[str, tuple[list[str], list[list]]]) -> bytes:
    out = ["ERMHDR\t19.12\t2025-06-27\tProject\tdemo\tdemo\tdemo\tProject Management\tUSD"]
    for name, (cols, rows) in tables.items():
        out.append(f"%T\t{name}")
        out.append("%F\t" + "\t".join(cols))
        for r in rows:
            out.append("%R\t" + "\t".join("" if v is None else str(v) for v in r))
    out.append("%E")
    return ("\n".join(out) + "\n").encode("utf-8")


def generate_demo_xer(seed: int = 7) -> bytes:
    rng = random.Random(seed)
    dd = DATA_DATE
    resources = [
        (1, "Civil Engineer", "RT_Labor"), (2, "Site Foreman", "RT_Labor"), (3, "Electrician", "RT_Labor"),
        (4, "Pipe Fitter", "RT_Labor"), (5, "Mobile Crane", "RT_Equip"), (6, "Concrete (m3)", "RT_Mat"),
    ]
    disc = {"Civil": ("CIV", "Civil Works", [1, 2, 5, 6]), "Mechanical": ("MECH", "Mechanical Works", [4, 2, 5]),
            "Electrical": ("ELEC", "Electrical Works", [3, 2])}
    code_vals = {}  # (type, short) -> id
    actv_types = [(1, "Discipline"), (2, "Phase"), (3, "Responsibility")]
    vid = 1
    actv_codes = []
    for tid, vals in ((1, [("CIV", "Civil Works"), ("MECH", "Mechanical Works"), ("ELEC", "Electrical Works")]),
                      (2, [("ENG", "Engineering"), ("PROC", "Procurement"), ("CON", "Construction")]),
                      (3, [("CONT", "Contractor"), ("OWN", "Owner")])):
        for short, name in vals:
            code_vals[(tid, short)] = vid
            actv_codes.append([vid, tid, short, name])
            vid += 1

    wbs_rows = [[1, 100, "", "Y", "DEMO", "Demo Plant Project (SYNTHETIC)"]]
    wbs_ids: dict[str, int] = {}
    nxt = 10
    l2_names = {"Civil": ["Foundations", "Structures", "Roads"], "Mechanical": ["Equipment", "Piping"], "Electrical": ["Power", "Instrumentation"]}
    for l1, subs in l2_names.items():
        wbs_ids[l1] = nxt
        wbs_rows.append([nxt, 100, 1, "N", l1[:4].upper(), l1])
        nxt += 1
        for s in subs:
            wbs_ids[f"{l1}/{s}"] = nxt
            wbs_rows.append([nxt, 100, wbs_ids[l1], "N", s[:4].upper(), s])
            nxt += 1

    tasks, taskrsrc, taskactv = [], [], []
    tid, trid, code_n = 1000, 1, 0
    offsets = {"Civil": 0, "Mechanical": 55, "Electrical": 110}
    tf_by_sub = {"Civil/Foundations": 0, "Civil/Structures": 0, "Civil/Roads": 35, "Mechanical/Equipment": 0,
                 "Mechanical/Piping": 4, "Electrical/Power": 6, "Electrical/Instrumentation": 28}
    for l1, subs in l2_names.items():
        short, _name, res_ids = disc[l1]
        for sub in subs:
            key = f"{l1}/{sub}"
            cursor = PROJ_START + timedelta(days=offsets[l1] + rng.randint(0, 10))
            slip = rng.choice([0, 0, 0, 3, 6])
            for i in range(rng.randint(11, 15)):
                tid += 1
                is_mile = i == 0 and rng.random() < 0.4
                dur = 0 if is_mile else rng.randint(4, 24)
                ps = cursor
                pf = ps + timedelta(days=max(dur, 0))
                cursor = pf + timedelta(days=1)
                slip = max(0, slip + rng.choice([-3, -2, -1, 0, 0, 0, 1, 2]))
                as_, af_ = ps + timedelta(days=slip), pf + timedelta(days=slip)
                if af_ <= dd:
                    status, act_s, act_f, frac = "TK_Complete", as_, af_, 1.0
                elif as_ <= dd:
                    status, act_s, act_f = "TK_Active", as_, None
                    frac = min(0.95, max(0.02, (dd - as_).days / max(dur, 1)))
                else:
                    status, act_s, act_f, frac = "TK_NotStart", None, None, 0.0
                pct_type = rng.choice(["CP_Phys", "CP_Phys", "CP_Drtn", "CP_Units"])
                phys = round(frac * 100 + rng.uniform(-6, 6)) if status == "TK_Active" else (100 if frac == 1 else 0)
                phys = max(1, min(99, phys)) if status == "TK_Active" else phys
                tf_d = tf_by_sub[key] if status != "TK_Complete" else 0
                if tf_by_sub[key] == 0 and slip > 6 and status != "TK_Complete":
                    tf_d = -min(slip, 20)
                ttype = "TT_Mile" if is_mile else "TT_Task"
                if l1 == "Civil" and sub == "Roads" and i == 0:
                    ttype = "TT_LOE"
                remain_hr = 0 if status == "TK_Complete" else round(dur * 8 * (1 - frac))
                early_s = as_ if status != "TK_NotStart" else as_
                tasks.append([
                    tid, 100, wbs_ids[key], f"{short}-{tid}", f"{sub}: activity {i + 1}", status, ttype,
                    pct_type, phys, dur * 8, remain_hr, _f(ps), _f(pf), _f(act_s), _f(act_f),
                    _f(early_s), _f(af_), tf_d * 8, 1,
                ])
                # assignments (two activities deliberately have none to exercise validation)
                if i not in (5,) or rng.random() > 0.3:
                    for rid in rng.sample(res_ids, k=min(len(res_ids), rng.choice([1, 2]))):
                        tgt = round(max(dur, 1) * rng.uniform(4, 14), 1) if rid != 6 else round(max(dur, 1) * rng.uniform(5, 30), 1)
                        act = round(tgt * (1.0 if status == "TK_Complete" else frac) * rng.uniform(0.85, 1.25), 1)
                        rem = 0 if status == "TK_Complete" else round(tgt * (1 - frac), 1)
                        taskrsrc.append([trid, tid, 100, rid, tgt, act, 0, rem])
                        trid += 1
                # codes (skip a few to exercise validation)
                if rng.random() > 0.03:
                    taskactv.append([tid, 100, 1, code_vals[(1, short)]])
                taskactv.append([tid, 100, 2, code_vals[(2, "CON" if i > 1 else rng.choice(["ENG", "PROC"]))]])
                taskactv.append([tid, 100, 3, code_vals[(3, rng.choice(["CONT", "OWN"]))]])

    tables = {
        "PROJECT": (["proj_id", "proj_short_name", "last_recalc_date", "plan_start_date", "scd_end_date"],
                    [[100, "DEMO-SYNTHETIC", _f(dd), _f(PROJ_START), _f(PROJ_START + timedelta(days=400))]]),
        "CALENDAR": (["clndr_id", "clndr_name", "day_hr_cnt"], [[1, "Standard 5 Day", 8]]),
        "PROJWBS": (["wbs_id", "proj_id", "parent_wbs_id", "proj_node_flag", "wbs_short_name", "wbs_name"], wbs_rows),
        "RSRC": (["rsrc_id", "rsrc_name", "rsrc_short_name", "rsrc_type"], [[r[0], r[1], r[1][:6], r[2]] for r in resources]),
        "ACTVTYPE": (["actv_code_type_id", "actv_code_type"], actv_types),
        "ACTVCODE": (["actv_code_id", "actv_code_type_id", "short_name", "actv_code_name"], actv_codes),
        "TASK": (["task_id", "proj_id", "wbs_id", "task_code", "task_name", "status_code", "task_type",
                  "complete_pct_type", "phys_complete_pct", "target_drtn_hr_cnt", "remain_drtn_hr_cnt",
                  "target_start_date", "target_end_date", "act_start_date", "act_end_date",
                  "early_start_date", "early_end_date", "total_float_hr_cnt", "clndr_id"], tasks),
        "TASKRSRC": (["taskrsrc_id", "task_id", "proj_id", "rsrc_id", "target_qty", "act_reg_qty", "act_ot_qty", "remain_qty"], taskrsrc),
        "TASKACTV": (["task_id", "proj_id", "actv_code_type_id", "actv_code_id"], taskactv),
    }
    return _write(tables)
