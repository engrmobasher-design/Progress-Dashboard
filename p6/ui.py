"""Presentation layer: CSS and small HTML components (all dynamic text is HTML-escaped)."""
from __future__ import annotations

import html

import numpy as np
import pandas as pd

NAVY, BLUE, ORANGE = "#14325C", "#4C78A8", "#F58518"
GOOD, WARN, BAD, GREY = "#2E8B57", "#E8A33D", "#D64545", "#8A94A6"
RAG_ACCENT = {"Behind": BAD, "Watch": WARN, "On Track": GOOD, "Ahead": GOOD, "Complete": GOOD, "n/a": GREY}

CSS = f"""
<style>
:root {{ --navy:{NAVY}; --blue:{BLUE}; --orange:{ORANGE}; --line:#E2E8F0; --bg:#F3F6FA; --ink:#1B2430; --mute:#65708A; }}
html, body, [class*="css"] {{ font-family: "Inter","Segoe UI",system-ui,-apple-system,Roboto,sans-serif; }}
.stApp {{ background: var(--bg); }}
header[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 1.1rem; padding-bottom: 3rem; max-width: 1600px; }}

/* ---- sidebar */
section[data-testid="stSidebar"] {{ background:#fff; border-right:1px solid var(--line); }}
section[data-testid="stSidebar"] .block-container {{ padding-top: 1rem; }}
.brand {{ display:flex; gap:10px; align-items:center; padding:2px 0 12px; border-bottom:1px solid var(--line); margin-bottom:10px; }}
.brand .logo {{ width:34px; height:34px; border-radius:8px; background:linear-gradient(135deg,{NAVY},#2C5A8C); color:#fff;
  display:flex; align-items:center; justify-content:center; font-weight:800; font-size:.8rem; letter-spacing:.5px; }}
.brand .t {{ font-weight:700; color:var(--navy); line-height:1.1; font-size:.98rem; }}
.brand .s {{ font-size:.72rem; color:var(--mute); }}
.side-h {{ font-size:.7rem; font-weight:700; letter-spacing:.09em; text-transform:uppercase; color:var(--mute);
  margin:14px 0 4px; padding-bottom:3px; border-bottom:1px solid var(--line); }}

/* ---- header */
.hdr {{ background:linear-gradient(105deg,{NAVY} 0%,#1E4A82 70%,#2C63A3 100%); color:#fff; border-radius:14px;
  padding:18px 24px 16px; box-shadow:0 4px 14px rgba(20,50,92,.22); margin-bottom:14px; }}
.hdr-top {{ display:flex; justify-content:space-between; align-items:flex-start; gap:16px; flex-wrap:wrap; }}
.hdr .eyebrow {{ font-size:.7rem; letter-spacing:.14em; text-transform:uppercase; opacity:.75; font-weight:600; }}
.hdr h1 {{ margin:2px 0 4px; font-size:1.6rem; font-weight:750; color:#fff; padding:0; line-height:1.2; }}
.hdr .meta {{ font-size:.84rem; opacity:.88; }}
.rag {{ padding:8px 16px; border-radius:10px; font-weight:700; text-align:center; background:rgba(255,255,255,.14); border:1px solid rgba(255,255,255,.3); }}
.rag .k {{ font-size:.66rem; letter-spacing:.12em; text-transform:uppercase; opacity:.85; }}
.rag .v {{ font-size:1.15rem; }}
.rag .dot {{ display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:6px; }}
.tl {{ margin-top:12px; }}
.tl .lab {{ display:flex; justify-content:space-between; font-size:.72rem; opacity:.85; margin-bottom:3px; }}
.tl .bar {{ height:7px; border-radius:6px; background:rgba(255,255,255,.2); position:relative; overflow:hidden; }}
.tl .bar i {{ position:absolute; left:0; top:0; bottom:0; border-radius:6px; background:#8FC1FF; }}
.chips {{ margin-top:12px; }}
.chip {{ display:inline-block; padding:3px 11px; border-radius:999px; font-size:.74rem; font-weight:600; margin:0 6px 4px 0;
  background:rgba(255,255,255,.16); color:#fff; border:1px solid rgba(255,255,255,.25); }}
.chip.warn {{ background:#FFE8B3; color:#6b4300; border-color:#FFE8B3; }}
.chip.bad {{ background:#F8CBCB; color:#7f1d1d; border-color:#F8CBCB; }}
.chip.ok {{ background:#CDEBD5; color:#14532d; border-color:#CDEBD5; }}

/* ---- kpi cards */
.kpi {{ background:#fff; border:1px solid var(--line); border-top:4px solid var(--accent,{NAVY}); border-radius:12px;
  padding:12px 16px 12px; box-shadow:0 1px 3px rgba(16,24,40,.06); height:100%; min-height:98px; }}
.kpi .l {{ font-size:.72rem; font-weight:700; letter-spacing:.06em; text-transform:uppercase; color:var(--mute); }}
.kpi .v {{ font-size:1.9rem; font-weight:750; color:var(--ink); line-height:1.15; margin-top:2px; }}
.kpi .v small {{ font-size:.95rem; font-weight:600; color:var(--mute); }}
.kpi .s {{ font-size:.78rem; color:var(--mute); margin-top:2px; }}
.hero {{ background:#fff; border:1px solid var(--line); border-top:4px solid {BLUE}; border-radius:12px; padding:12px 18px 14px;
  box-shadow:0 1px 3px rgba(16,24,40,.06); min-height:98px; }}
.hero .top {{ display:flex; justify-content:space-between; align-items:center; }}
.hero .l {{ font-size:.72rem; font-weight:700; letter-spacing:.06em; text-transform:uppercase; color:var(--mute); }}
.pill {{ padding:2px 10px; border-radius:999px; font-size:.76rem; font-weight:700; color:#fff; }}
.hero .row {{ display:flex; align-items:center; gap:10px; margin-top:7px; font-size:.82rem; color:var(--ink); }}
.hero .row .n {{ width:56px; color:var(--mute); font-weight:600; }}
.hero .row .b {{ flex:1; height:11px; background:#EDF1F6; border-radius:7px; overflow:hidden; }}
.hero .row .b i {{ display:block; height:100%; border-radius:7px; }}
.hero .row .p {{ width:58px; text-align:right; font-weight:750; font-size:.98rem; }}

/* ---- section titles */
.sec {{ margin:22px 0 8px; padding-left:10px; border-left:4px solid {BLUE}; }}
.sec .t {{ font-size:1.08rem; font-weight:700; color:var(--navy); }}
.sec .c {{ font-size:.8rem; color:var(--mute); margin-top:1px; }}

/* ---- tabs */
div[data-baseweb="tab-list"] {{ gap:2px; border-bottom:2px solid var(--line); }}
button[role="tab"] {{ padding:9px 16px; font-weight:600; color:var(--mute); border-radius:8px 8px 0 0; }}
button[role="tab"][aria-selected="true"] {{ color:var(--navy); background:#fff; }}
div[data-baseweb="tab-highlight"] {{ background:{NAVY}; height:3px; }}

/* ---- cards for charts / tables */
div[data-testid="stPlotlyChart"], div[data-testid="stDataFrame"] {{ background:#fff; border:1px solid var(--line); border-radius:12px;
  padding:6px 8px; box-shadow:0 1px 3px rgba(16,24,40,.05); }}
div[data-testid="stAlert"] {{ border-radius:10px; }}
.stDownloadButton button, .stButton button[kind="primary"] {{ background:{NAVY}; color:#fff; border:0; border-radius:8px; font-weight:600; }}
.stDownloadButton button:hover, .stButton button[kind="primary"]:hover {{ background:#1E4A82; color:#fff; }}
.foot {{ color:var(--mute); font-size:.74rem; text-align:center; margin-top:28px; }}
</style>
"""


def _e(x) -> str:
    return html.escape(str(x))


def fmt(v, nd: int = 1, suffix: str = "") -> str:
    return "—" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:,.{nd}f}{suffix}"


def brand(title: str, subtitle: str) -> str:
    return f'<div class="brand"><div class="logo">P6</div><div><div class="t">{_e(title)}</div><div class="s">{_e(subtitle)}</div></div></div>'


def side_heading(text: str) -> str:
    return f'<div class="side-h">{_e(text)}</div>'


def section(title: str, caption: str | None = None) -> str:
    cap = f'<div class="c">{_e(caption)}</div>' if caption else ""
    return f'<div class="sec"><div class="t">{_e(title)}</div>{cap}</div>'


def kpi(label: str, value: str, sub: str = "", accent: str = NAVY, unit: str = "") -> str:
    u = f" <small>{_e(unit)}</small>" if unit else ""
    s = f'<div class="s">{_e(sub)}</div>' if sub else '<div class="s">&nbsp;</div>'
    return f'<div class="kpi" style="--accent:{accent}"><div class="l">{_e(label)}</div><div class="v">{_e(value)}{u}</div>{s}</div>'


def hero(planned: float, actual: float, sv: float, spi: float, rag: str) -> str:
    def bar(name: str, v: float, color: str) -> str:
        w = 0 if v is None or np.isnan(v) else max(0, min(100, v))
        return (f'<div class="row"><span class="n">{name}</span><span class="b"><i style="width:{w:.1f}%;background:{color}"></i></span>'
                f'<span class="p">{fmt(v, 1, "%")}</span></div>')

    accent = RAG_ACCENT.get(rag, GREY)
    return (f'<div class="hero" style="border-top-color:{accent}"><div class="top"><span class="l">Overall weighted progress</span>'
            f'<span class="pill" style="background:{accent}">{_e(rag)} · {fmt(sv, 1, " pp")} · SPI {fmt(spi, 2)}</span></div>'
            f'{bar("Planned", planned, BLUE)}{bar("Actual", actual, ORANGE)}</div>')


def header(name: str, info: dict, dd: pd.Timestamp, rag: str, sv: float, chips: list[tuple[str, str]]) -> str:
    start, finish = info.get("plan_start"), info.get("scheduled_finish")
    meta = [] if rag == "n/a" else [f"Data date <b>{dd:%d %b %Y}</b>"]
    tl = ""
    if start is not None and finish is not None and not pd.isna(start) and not pd.isna(finish):
        meta.insert(0, f"Programme {start:%d %b %Y} → {finish:%d %b %Y}")
        total = (finish - start).days
        pct = 100 * (dd - start).days / total if total > 0 else 0
        pct = max(0, min(100, pct))
        tl = (f'<div class="tl"><div class="lab"><span>Time elapsed {pct:.0f}% of programme duration</span>'
              f'<span>{max(0, (finish.normalize() - dd).days):,} days to scheduled finish</span></div>'
              f'<div class="bar"><i style="width:{pct:.1f}%"></i></div></div>')
    if info.get("export_version"):
        meta.append(f"P6 export v{_e(info['export_version'])}")
    color = RAG_ACCENT.get(rag, GREY)
    badge = "" if rag == "n/a" else (f'<div class="rag"><div class="k">Schedule status</div><div class="v"><span class="dot" style="background:{color}"></span>'
             f'{_e(rag)} ({fmt(sv, 1, " pp")})</div></div>')
    chip_html = "".join(f'<span class="chip {k}">{_e(t)}</span>' for k, t in chips)
    return (f'<div class="hdr"><div class="hdr-top"><div><div class="eyebrow">Project progress dashboard</div>'
            f'<h1>{_e(name)}</h1><div class="meta">{" &nbsp;·&nbsp; ".join(meta)}</div></div>{badge}</div>{tl}'
            f'<div class="chips">{chip_html}</div></div>')
