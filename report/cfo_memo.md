# Zippto Night Owl: 1-Page CFO Memo & AI Judgment

**To:** CFO & Leadership Team, Zippto  
**From:** Data Analyst (Gen AI Case Study)  
**Date:** December 22, 2026  
**Subject:** Recommendation on Midnight–4 AM ("Night Owl") & Free-Delivery Waiver

---

## Decision
**Pause the blanket night free-delivery waiver immediately**, starting with **Hyderabad**, and do **not** scale free delivery across nights without gating it behind a minimum basket threshold or targeted customer segment. Night operations can remain under observation, but subsidizing delivery fees on low-AOV late-night baskets destroys contribution margin without creating a durable habit.

## Three Pieces of Evidence

1. **Night orders are contribution-margin negative across the business—and bleed hardest in Hyderabad.**
   - Post-launch (on or after 28 Sep 2026, 00:00 IST), **night orders average `-Rs 21.52/order`** versus **`+Rs 97.17/order` during the day** (net revenue after discounts, minus rider, packaging, and fixed night store cost of `Rs 2,300/store-night`).
   - **Hyderabad** has the most negative night unit economics at **`-Rs 52.14/night order`**.
   - Night AOV is **`Rs 475.08`** vs. **`Rs 575.30`** during the day, even though night on-time delivery is stronger (**`80.31%`** vs. **`66.58%`**).

2. **Free delivery lifts order frequency (+14.85%), but collapses margin (-30.96%) with zero AOV lift.**
   - Randomization passes with **no SRM** (`free_delivery = 21,098`, `control = 20,902`, `chi2 = 0.9147`, `p = 0.3389`).
   - Night orders per assigned user rose from **`0.6501` (control)** to **`0.7467` (free delivery)**—a **`+14.85%` lift** (`p = 1.66e-10`).
   - However, **contribution margin before store cost per assigned user dropped `-30.96%`** (**`Rs 27.82`** vs. **`Rs 40.30`**, diff **`-Rs 12.48/user`**, `p = 5.50e-48`).
   - Neither **AOV** (`Rs 475.54` vs. `Rs 474.54`, `+0.21%`, `p = 0.71`) nor **conversion** (`21.53%` vs. `21.18%`, `+1.67%`, `p = 0.38`) moved meaningfully.

3. **The demand lift is a novelty spike, and night refund rates are more than double daytime.**
   - Weekly lift decayed steadily from **`+36.57%` in Week 1** to **`+12.05%` in Week 3**, **`+7.47%` in Week 7**, and **`-0.03%` in Week 8**—proving free delivery did not build a durable habit.
   - **Refund rate at night is `3.75%`** of GMV compared to **`1.67%` during the day**, further eroding unit economics despite higher on-time delivery.

## Key Risks & Mitigations
- **Churn from fee reversion:** Users acquired during Week 1–2 may drop off when free delivery ends. *Mitigation:* Test a phased rollout (keep a small minimum-order threshold, e.g., `Rs 600+`, instead of a hard cutoff).
- **Fixed store-cost drag:** Night-enabled stores incur `Rs 2,300/store-night` regardless of volume. *Mitigation:* Evaluate consolidating night-enabled dark stores in low-volume zones—especially Hyderabad—before exiting the window entirely.
- **Unmeasured spillover & refund root cause:** Check whether night orders cannibalized daytime orders, and audit why night refunds are `2.2x` higher (stockouts, fraud, or handoff errors).

---

## M7: AI Judgment & Verification

- **Where AI helped:** Scaffolding the Python pipeline (`clean_and_audit.py`, `analysis_q1_to_q12.py`, `experiment_analysis.py`), drafting the Streamlit dashboard (`dashboard/app.py`), and structuring the CFO memo narrative.
- **How I verified every output:**
  - Cross-checked raw vs. cleaned counts (`316,981` delivered orders, `3,579` duplicates removed, `102,224` raw UTC rows converted to IST).
  - Verified the exact margin formula against `cost_sheet.json` (`0.22 * (GMV - discount) + delivery_fee - rider - packaging`) plus fixed night store costs (`Rs 2,300/store-night`).
  - Checked Intent-to-Treat (ITT) denominators (`21,098` vs. `20,902`), SRM p-value (`0.3389`), 95% confidence intervals, and weekly lift decay in `outputs/experiment_summary.csv` and `outputs/experiment_weekly.csv`.
- **One place AI / naive logic was wrong (caught & fixed):**
  - On the initial cleaning pass, treating `created_at` timestamps as IST without isolating mixed **UTC rows** (`legacy_pos` / `%Z`, `102,224` raw rows) would have shifted orders across the **00:00–04:00 IST midnight boundary** and corrupted Q3, Q6, and Q12. Likewise, refund rows had to be separated *before* deduplicating non-refund orders so legitimate refunds weren't dropped or miscounted.