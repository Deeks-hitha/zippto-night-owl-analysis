# Zippto Night Owl — Unit Economics & Experiment Analysis

**Live Dashboard:** https://zippto-night-owl-analysis-oy64ttta9fidssiabskyvm.streamlit.app  
**CFO Memo & AI Judgment:** [`report/cfo_memo.md`](report/cfo_memo.md)

## Executive Summary
Blanket free delivery during the 00:00–04:00 IST "Night Owl" window lifts order frequency (**+14.85%**, `p = 1.66e-10`) but destroys contribution margin before store cost (**-30.96%**, `p = 5.50e-48`) and decays to **-0.03% lift by Week 8**. Overall night orders are **-Rs 21.52/order** vs. **+Rs 97.17/order** during the day, with **Hyderabad** deepest in the red (**-Rs 52.14/night order**).

## Repository Structure
- `notebooks/clean_and_audit.py` — M1 data cleaning & audit (duplicates, city spellings, UTC→IST, refunds, test orders)
- `notebooks/analysis_q1_to_q12.py` — M2 unit economics & M3 Q1–Q12 business questions
- `notebooks/experiment_analysis.py` — M4 SRM check, ITT readout, 95% CIs, p-values, and Week 1–8 novelty decay
- `dashboard/app.py` — M5 live interactive Streamlit dashboard
- `outputs/` — Exported CSV answer tables (`answers_table.csv`, `city_night_margin.csv`, `experiment_summary.csv`, `experiment_weekly.csv`)
- `report/cfo_memo.md` — M6 1-page CFO memo & M7 AI judgment

## Q1–Q12 Summary
| # | Metric | Answer |
|---|--------|--------|
| 1 | Delivered orders (all 16 weeks, cleaned) | `316,981` |
| 2 | Net GMV by city since launch (ranked) | Bengaluru: `32,115,536.38`; Mumbai: `29,155,097.27`; Gurugram: `17,009,850.14`; Hyderabad: `16,810,593.12` |
| 3 | Night order share since launch | `16.89%` |
| 4 | AOV (Night vs. Day) | Night `475.08`, Day `575.30` |
| 5 | On-time % (Night vs. Day) | Night `80.31%`, Day `66.58%` |
| 6 | Contribution margin / order (incl. store cost) | Night `Rs -21.52`, Day `Rs 97.17` |
| 7 | Most negative city (night CM / order) | Hyderabad (`Rs -52.14/night order`) |
| 8 | Night repeat rate (2+ night orders) | `85.72%` |
| 9 | Refund rate (Night vs. Day) | Night `3.75%`, Day `1.67%` |
| 10 | Duplicate order rows removed | `3,579` |
| 11 | Raw rows with UTC timestamps | `102,224` |
| 12 | Experiment (night orders/user & lift) | Free `0.7467`, Control `0.6501`, Lift `14.85%` |