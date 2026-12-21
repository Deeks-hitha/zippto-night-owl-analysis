import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

raw_dir = Path("data/raw")
clean_dir = Path("data/clean")
out_dir = Path("outputs")
out_dir.mkdir(parents=True, exist_ok=True)

delivered = pd.read_csv(clean_dir / "delivered_orders_clean.csv")
stores = pd.read_csv(raw_dir / "stores.csv")
exp = pd.read_csv(raw_dir / "experiment_assignment.csv")
rider_cost = pd.read_csv(raw_dir / "cost_rider_by_hour.csv")
with open(raw_dir / "cost_sheet.json") as f:
    cost_sheet = json.load(f)

delivered["created_at_ist"] = pd.to_datetime(delivered["created_at_ist"])
LAUNCH_TS = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
night = delivered[(delivered["created_at_ist"] >= LAUNCH_TS) & (delivered["is_night"] == True)].copy()

night = night.merge(rider_cost, left_on="hour_ist", right_on="hour", how="left").drop(columns=["hour"])
night["net_revenue"] = (
    cost_sheet["gross_margin_on_goods"] * (night["gmv"] - night["discount"])
    + night["delivery_fee"]
)
night["cm_before_store"] = night["net_revenue"] - night["rider_cost_per_order"] - cost_sheet["packaging_cost_per_order"]

# 1. Randomization / SRM check
grp_counts = exp["experiment_group"].value_counts()
n_free = int(grp_counts.get("free_delivery", 0))
n_ctrl = int(grp_counts.get("control", 0))
srm_chi2, srm_p = stats.chisquare([n_free, n_ctrl])
print(f"SRM check: free_delivery={n_free}, control={n_ctrl}, chi2={srm_chi2:.4f}, p={srm_p:.4f}")

# 2. User-level ITT metrics
user_agg = (
    night.groupby("customer_id")
    .agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_cm_before_store=("cm_before_store", "sum"),
    )
    .reset_index()
)
users = exp[["customer_id", "experiment_group"]].drop_duplicates("customer_id").merge(
    user_agg, on="customer_id", how="left"
)
users[["night_orders", "night_gmv", "night_cm_before_store"]] = users[
    ["night_orders", "night_gmv", "night_cm_before_store"]
].fillna(0)
users["converted"] = (users["night_orders"] > 0).astype(int)

free = users[users["experiment_group"] == "free_delivery"]
ctrl = users[users["experiment_group"] == "control"]

def diff_ci_p(a, b, is_prop=False):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    diff = a.mean() - b.mean()
    if is_prop:
        p_pool = (a.sum() + b.sum()) / (len(a) + len(b))
        se_pool = np.sqrt(p_pool * (1 - p_pool) * (1 / len(a) + 1 / len(b)))
        z = diff / se_pool if se_pool > 0 else 0.0
        p_val = 2 * (1 - stats.norm.cdf(abs(z)))
        se_ci = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    else:
        t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
        se_ci = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    ci_low, ci_high = diff - 1.96 * se_ci, diff + 1.96 * se_ci
    return a.mean(), b.mean(), diff, ci_low, ci_high, p_val

rows = []
for name, col, is_prop in [
    ("conversion_rate", "converted", True),
    ("night_orders_per_user", "night_orders", False),
    ("night_gmv_per_user", "night_gmv", False),
    ("night_cm_before_store_per_user", "night_cm_before_store", False),
]:
    m_f, m_c, diff, lo, hi, p = diff_ci_p(free[col], ctrl[col], is_prop=is_prop)
    rel_lift = (diff / m_c * 100) if m_c != 0 else np.nan
    rows.append({
        "metric": name, "free_delivery": m_f, "control": m_c,
        "diff": diff, "ci95_low": lo, "ci95_high": hi, "p_value": p, "rel_lift_pct": rel_lift
    })

# Night AOV (order-level)
night_exp = night.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
aov_f = night_exp.loc[night_exp["experiment_group"] == "free_delivery", "gmv"]
aov_c = night_exp.loc[night_exp["experiment_group"] == "control", "gmv"]
m_f, m_c, diff, lo, hi, p = diff_ci_p(aov_f, aov_c, is_prop=False)
rows.append({
    "metric": "night_aov_order_level", "free_delivery": m_f, "control": m_c,
    "diff": diff, "ci95_low": lo, "ci95_high": hi, "p_value": p, "rel_lift_pct": diff / m_c * 100
})

summary = pd.DataFrame(rows)
summary.to_csv(out_dir / "experiment_summary.csv", index=False)
print("\n=== EXPERIMENT SUMMARY ===")
print(summary.to_string(index=False))

# 3. Novelty effect over weeks (Weeks 1-8 since launch)
night_exp["week_since_launch"] = ((night_exp["created_at_ist"] - LAUNCH_TS).dt.days // 7) + 1
weekly_orders = (
    night_exp.groupby(["week_since_launch", "experiment_group"])
    .size()
    .unstack(fill_value=0)
)
weekly_rate = pd.DataFrame({
    "free_per_user": weekly_orders.get("free_delivery", 0) / max(n_free, 1),
    "ctrl_per_user": weekly_orders.get("control", 0) / max(n_ctrl, 1),
})
weekly_rate["lift_pct"] = (weekly_rate["free_per_user"] - weekly_rate["ctrl_per_user"]) / weekly_rate["ctrl_per_user"].replace(0, np.nan) * 100
weekly_rate.to_csv(out_dir / "experiment_weekly.csv")
print("\n=== WEEKLY NOVELTY CHECK ===")
print(weekly_rate.round(4).to_string())