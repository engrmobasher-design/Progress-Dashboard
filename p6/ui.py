"""Presentation layer: CSS and small HTML components (all dynamic text is HTML-escaped)."""
from __future__ import annotations

import html

import numpy as np
import pandas as pd

NAVY, BLUE, ORANGE = "#14325C", "#257DE0", "#F47230"
GOOD, WARN, BAD, GREY = "#0AAC23", "#F2A600", "#DC3C3D", "#8A94A6"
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
.kpi, .hero {{ position:relative; overflow:hidden; background:#fff; border:1px solid var(--line); border-radius:12px;
  box-shadow:0 1px 3px rgba(16,24,40,.06); }}
.kpi::before, .hero::before {{ content:""; position:absolute; left:0; top:0; bottom:0; width:6px; background:var(--accent,{NAVY}); }}
.kpi {{ padding:12px 16px 12px 22px; height:100%; min-height:98px; }}
.kpi .l {{ font-size:.72rem; font-weight:700; letter-spacing:.06em; text-transform:uppercase; color:var(--mute); }}
.kpi .v {{ font-size:1.9rem; font-weight:750; color:var(--ink); line-height:1.15; margin-top:2px; }}
.kpi .v small {{ font-size:.95rem; font-weight:600; color:var(--mute); }}
.kpi .s {{ font-size:.78rem; color:var(--mute); margin-top:2px; }}
.hero {{ padding:12px 18px 14px 24px; min-height:98px; }}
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

/* ---- chrome: hide Deploy, compact expander for data notes */
[data-testid="stAppDeployButton"], .stAppDeployButton {{ display:none !important; }}
div[data-testid="stExpander"] {{ background:#fff; border:1px solid var(--line); border-radius:10px; box-shadow:0 1px 3px rgba(16,24,40,.05); }}
div[data-testid="stExpander"] summary {{ font-weight:600; color:var(--navy); }}

/* ---- tabs */
div[role="tablist"] {{ gap:2px; border-bottom:2px solid var(--line); }}
[role="tab"] {{ padding:9px 16px; font-weight:600; color:var(--mute); border-radius:8px 8px 0 0; }}
[role="tab"][aria-selected="true"] {{ color:var(--navy); background:#fff; }}
div[data-baseweb="tab-highlight"] {{ background:{NAVY}; height:3px; }}

/* ---- cards for charts / tables */
div[data-testid="stPlotlyChart"], div[data-testid="stDataFrame"] {{ background:#fff; border:1px solid var(--line); border-radius:12px;
  padding:6px 8px; box-shadow:0 1px 3px rgba(16,24,40,.05); }}
div[data-testid="stAlert"] {{ border-radius:10px; }}
.stDownloadButton button, .stButton button[kind="primary"] {{ background:{NAVY}; color:#fff; border:0; border-radius:8px; font-weight:600; }}
.stDownloadButton button:hover, .stButton button[kind="primary"]:hover {{ background:#1E4A82; color:#fff; }}
.msgs {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:10px; }}
.msg {{ background:#fff; border:1px solid var(--line); border-left:5px solid var(--c); border-radius:10px; padding:11px 15px;
  font-size:.9rem; line-height:1.45; color:var(--ink); box-shadow:0 1px 3px rgba(16,24,40,.05); }}
.msg.bad {{ --c:{BAD}; }} .msg.warn {{ --c:{WARN}; }} .msg.good {{ --c:{GOOD}; }} .msg.info {{ --c:{BLUE}; }}
.foot {{ color:var(--mute); font-size:.74rem; text-align:center; margin-top:28px; }}

/* ---- header v2 */
.hx {{ position:relative; overflow:hidden; border-radius:16px; color:#fff; padding:20px 26px 18px; margin-bottom:14px;
  background:radial-gradient(1200px 300px at 100% -20%, rgba(94,160,255,.35), transparent 60%), linear-gradient(110deg,#0F2748 0%,#17406F 60%,#1E5391 100%);
  box-shadow:0 8px 24px rgba(15,39,72,.25); }}
.hx::after {{ content:""; position:absolute; right:-60px; bottom:-90px; width:260px; height:260px; border-radius:50%; border:30px solid rgba(255,255,255,.05); }}
.hx-top {{ display:flex; justify-content:space-between; align-items:flex-start; gap:18px; flex-wrap:wrap; position:relative; z-index:1; }}
.hx .eyebrow {{ font-size:.68rem; letter-spacing:.18em; text-transform:uppercase; color:#9CC4F5; font-weight:700; }}
.hx h1 {{ margin:3px 0 2px; padding:0; font-size:1.85rem; line-height:1.15; font-weight:780; color:#fff; letter-spacing:-.01em; }}
.hx .sub {{ font-size:.86rem; color:#C9DBF2; }}
.hx-status {{ display:flex; align-items:center; gap:12px; background:rgba(255,255,255,.1); border:1px solid rgba(255,255,255,.22);
  backdrop-filter:blur(4px); border-radius:12px; padding:10px 16px; }}
.hx-status .ring {{ width:12px; height:12px; border-radius:50%; box-shadow:0 0 0 5px rgba(255,255,255,.12); }}
.hx-status .k {{ font-size:.64rem; letter-spacing:.14em; text-transform:uppercase; color:#B9D1EE; font-weight:700; }}
.hx-status .v {{ font-size:1.2rem; font-weight:760; line-height:1.15; }}
.hx-status .v small {{ font-size:.82rem; font-weight:600; opacity:.9; }}
.tline {{ position:relative; z-index:1; margin:22px 4px 6px; }}
.tline .track {{ height:8px; border-radius:6px; background:rgba(255,255,255,.18); position:relative; }}
.tline .fill {{ position:absolute; left:0; top:0; bottom:0; border-radius:6px; background:linear-gradient(90deg,#5EA0FF,#9CC9FF); }}
.tline .mark {{ position:absolute; top:-5px; width:18px; height:18px; margin-left:-9px; border-radius:50%; background:#fff; border:4px solid #2F7BEA; box-shadow:0 2px 6px rgba(0,0,0,.35); }}
.tline .tag {{ position:absolute; top:-30px; transform:translateX(-50%); white-space:nowrap; font-size:.72rem; font-weight:700; background:#fff; color:#14325C;
  padding:2px 9px; border-radius:999px; box-shadow:0 2px 6px rgba(0,0,0,.25); }}
.tline .ends {{ display:flex; justify-content:space-between; margin-top:9px; font-size:.74rem; color:#C9DBF2; }}
.tline .ends b {{ color:#fff; }}
.tiles {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin-top:14px; position:relative; z-index:1; }}
.tile {{ background:rgba(255,255,255,.08); border:1px solid rgba(255,255,255,.16); border-radius:10px; padding:8px 12px; }}
.tile .k {{ font-size:.64rem; letter-spacing:.12em; text-transform:uppercase; color:#A9C6E8; font-weight:700; }}
.tile .v {{ font-size:1.02rem; font-weight:700; margin-top:1px; }}
.hx .chips {{ position:relative; z-index:1; margin-top:12px; }}

/* ---- polish v3 */
.kpi {{ transition:box-shadow .15s ease, transform .15s ease; }}
.kpi:hover {{ box-shadow:0 6px 16px rgba(16,24,40,.10); transform:translateY(-1px); }}
div[data-testid="stPlotlyChart"] {{ padding:10px 12px 4px; }}
div[data-testid="stPlotlyChart"]:hover, div[data-testid="stDataFrame"]:hover {{ box-shadow:0 4px 14px rgba(16,24,40,.08); }}
div[role="tablist"] {{ background:#fff; border:1px solid var(--line); border-radius:12px; padding:4px; gap:4px;
  box-shadow:0 1px 3px rgba(16,24,40,.05); margin-bottom:10px; overflow-x:auto; }}
div[role="tablist"] [role="tab"] {{ border-radius:8px; padding:8px 14px; white-space:nowrap; }}
div[role="tablist"] [role="tab"]:hover {{ background:#F1F5FB; color:var(--navy); }}
div[role="tablist"] [role="tab"][aria-selected="true"] {{ background:{NAVY}; color:#fff; }}
div[role="tablist"] [role="tab"][aria-selected="true"] * {{ color:#fff !important; }}
div[data-baseweb="tab-highlight"], div[data-baseweb="tab-border"] {{ display:none; }}
div[data-testid="stTextInput"] input {{ border-radius:10px; }}
.sheets {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(220px,1fr)); gap:10px; }}
.sheet {{ display:flex; gap:10px; align-items:center; background:#fff; border:1px solid var(--line); border-radius:10px; padding:10px 14px;
  box-shadow:0 1px 3px rgba(16,24,40,.05); }}
.sheet .ic {{ width:30px; height:30px; border-radius:8px; background:#E8F5EC; color:#1D6F42; display:flex; align-items:center; justify-content:center; font-size:1rem; }}
.sheet .n {{ font-weight:650; color:var(--ink); font-size:.88rem; }}
.sheet .r {{ font-size:.74rem; color:var(--mute); }}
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
    return (f'<div class="hero" style="--accent:{accent}"><div class="top"><span class="l">Overall weighted progress</span>'
            f'<span class="pill" style="background:{accent}">{_e(rag)} · {fmt(sv, 1, " pp")} · SPI {fmt(spi, 2)}</span></div>'
            f'{bar("Planned", planned, BLUE)}{bar("Actual", actual, ORANGE)}</div>')


def header(name: str, info: dict, dd: pd.Timestamp, rag: str, sv: float, chips: list[tuple[str, str]]) -> str:
    start, finish = info.get("plan_start"), info.get("scheduled_finish")
    has_prog = start is not None and finish is not None and not pd.isna(start) and not pd.isna(finish)
    landing = rag == "n/a"
    sub = "" if landing else (f"{start:%d %b %Y} → {finish:%d %b %Y}" if has_prog else f"Data date {dd:%d %b %Y}")
    status = ""
    if not landing:
        color = RAG_ACCENT.get(rag, GREY)
        status = (f'<div class="hx-status"><span class="ring" style="background:{color}"></span><div><div class="k">Schedule status</div>'
                  f'<div class="v">{_e(rag)} <small>{_e(fmt(sv, 1, " pp"))} vs plan</small></div></div></div>')
    tline, tiles = "", ""
    if has_prog and not landing:
        total = max((finish - start).days, 1)
        pct = max(0.0, min(100.0, 100 * (dd - start).days / total))
        left_days = max(0, (finish.normalize() - dd).days)
        tline = (f'<div class="tline"><div class="track"><div class="fill" style="width:{pct:.1f}%"></div>'
                 f'<div class="tag" style="left:{min(max(pct, 9), 91):.1f}%">Data date · {dd:%d %b %Y} · {pct:.0f}% elapsed</div>'
                 f'<div class="mark" style="left:{pct:.1f}%"></div></div>'
                 f'<div class="ends"><span>Start <b>{start:%d %b %Y}</b></span><span><b>{left_days:,}</b> days remaining</span>'
                 f'<span>Finish <b>{finish:%d %b %Y}</b></span></div></div>')
        dur_m = total / 30.44
        items = [("Data date", f"{dd:%d %b %Y}"), ("Programme", f"{dur_m:.0f} months"), ("Time elapsed", f"{pct:.0f}%"),
                 ("Remaining", f"{left_days:,} days")]
        if info.get("export_version"):
            items.append(("P6 export", f"v{info['export_version']}"))
        tiles = '<div class="tiles">' + "".join(f'<div class="tile"><div class="k">{_e(k)}</div><div class="v">{_e(v)}</div></div>' for k, v in items) + "</div>"
    chip_html = "".join(f'<span class="chip {k}">{_e(t)}</span>' for k, t in chips)
    return (f'<div class="hx"><div class="hx-top"><div><div class="eyebrow">Project progress dashboard</div><h1>{_e(name)}</h1>'
            f'<div class="sub">{_e(sub)}</div></div>{status}</div>{tline}{tiles}<div class="chips">{chip_html}</div></div>')


def sheet_list(sheets: list[tuple[str, int]]) -> str:
    return '<div class="sheets">' + "".join(
        f'<div class="sheet"><span class="ic">▦</span><div><div class="n">{_e(n)}</div><div class="r">{r:,} rows</div></div></div>'
        for n, r in sheets) + "</div>"


def insight_cards(cards: list[tuple[str, str]]) -> str:
    """cards: (kind, html) - html must already be escaped by the caller."""
    return '<div class="msgs">' + "".join(f'<div class="msg {k}">{h}</div>' for k, h in cards) + "</div>"
