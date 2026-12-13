# Primavera P6 Project Progress Dashboard

Interactive Streamlit dashboard built from a Primavera P6 **XER** export (optionally plus a baseline XER).
Designed for Project Managers, Planning Managers and Senior Management.

## Run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Upload the updated `.xer` in the sidebar (and a baseline `.xer` if you have one).
The sidebar toggle *Use SYNTHETIC demo schedule* loads fake data purely to explore the layout.

### AI insights (Groq)
Add the key as `GROQ_API_KEY` in `.streamlit/secrets.toml` (git-ignored) or as an environment / Codespaces secret.
Optional: `GROQ_MODEL`. Only summary figures are sent, never the XER.

## What it provides
| Area | Content |
|---|---|
| Executive Summary | KPI cards, S-curve, status doughnut, WBS & discipline planned-vs-actual, computed key messages |
| Progress Analysis | Overall table, status summary, progress-basis audit, activity-level variance table (searchable) |
| WBS & Codes | WBS, Sub-WBS, any Activity-Code type, Discipline |
| Resources | Budget / actual / remaining / planned-to-date / earned, utilisation chart |
| Schedule Performance | Behind, late start, late finish, negative variance, critical & near-critical, delay drivers |
| Monthly Progress | Planned vs actual per month + cumulative |
| Data Validation | Missing / duplicate / inconsistent records, field availability, data date, baseline source |
| Excel Reports | One formatted workbook of all tables (respects filters) + methodology sheet |

Filters (sidebar, apply to every chart and table): WBS, Sub-WBS, Activity code, Discipline, Resource (+type), Status, Date period.

## Calculation rules (full text in the app's *Methodology* tab)
* **Weighted** progress everywhere: `Σ(weight × progress) / Σ(weight)`; weight = budgeted units (default), original duration, or count. Never a simple average.
* **Actual %** per activity follows its own P6 *% Complete Type* (Physical / Duration / Units); Completed = 100, Not Started = 0. Fallbacks are flagged per activity.
* **Planned %** is linear between baseline (or planned/target) start and finish at the data date.
* Critical = open activity with total float ≤ threshold (default 0 d); near-critical ≤ 10 d (configurable).

## Limitations (stated in the app too)
* Without a baseline XER, P6 *target* dates are the planned reference, not a frozen baseline.
* A single XER has no progress history, so the actual S-curve / monthly actuals are **reconstructed from actual dates** and labelled so.
* Criticality uses stored total float, not a recalculated longest path.
* Missing data is reported, never invented.

## Tests
```bash
pip install -r requirements-dev.txt
pytest
```
`p6/demo.py` generates the synthetic schedule used by the tests and demo toggle.
