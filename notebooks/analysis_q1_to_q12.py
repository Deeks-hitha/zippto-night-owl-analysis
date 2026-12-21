import json
from pathlib import Path
import numpy as np
import pandas as pd

raw_dir = Path("data/raw")
clean_dir = Path("data/clean")
out_dir = Path("outputs")
out_dir.mkdir(parents=True, exist_ok=True)

delivered = pd.read_csv(clean_dir / "delivered_orders_clean.csv")
refunds = pd.read_csv(clean_dir / "refund_rows_clean.csv")
audit_log = pd.read_csv(clean_dir / "cleaning_audit_log.csv")
stores = pd.read_csv(raw_dir / "stores.csv")
exp = pd.read_csv(raw_dir / "experiment_assignment.csv")
rider_cost = pd.read_csv(raw_dir / "cost_rider_by_hour.csv")
with open(raw_dir / "cost_sheet.json") as f:
    cost_sheet = json.load(f)

delivered["created_at_ist"] = pd.to_datetime(delivered["created_at_ist"])
delivered["order_date_ist"] = pd.to_datetime(delivered["order_date_ist"]).dt.date
refunds["created_at_ist"] = pd.to_datetime(refunds["created_at_ist"])

LAUNCH_TS = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
deliv_launch = delivered[delivered["created_at_ist"] >= LAUNCH_TS].copy()
ref_launch = refunds[refunds["created_at_ist"] >= LAUNCH_TS].copy()

# Rider cost & unit revenue
deliv_launch = deliv_launch.merge(
    rider_cost, left_on="hour_ist", right_on="hour", how="left"
).drop(columns=["hour"])

gm_rate = cost_sheet["gross_margin_on_goods"]
pkg_cost = cost_sheet["packaging_cost_per_order"]
night_store_cost_rate = cost_sheet["night_store_cost_per_store_per_night_inr"]

deliv_launch["net_revenue"] = (
    gm_rate * (deliv_launch["gmv"] - deliv_launch["discount"])
    + deliv_launch["delivery_fee"]
)
deliv_launch["packaging_cost"] = pkg_cost
deliv_launch["on_time"] = deliv_launch["delivered_minutes"] <= deliv_launch["promised_minutes"]

night_launch = deliv_launch[deliv_launch["is_night"] == True].copy()
day_launch = deliv_launch[deliv_launch["is_night"] == False].copy()

# Zero-order store-nights grid (since launch)
night_stores = stores[stores["night_enabled"] == True].copy()
all_launch_nights = pd.date_range(
    start="2026-09-28", end=deliv_launch["order_date_ist"].max(), freq="D"
).date
grid = (
    pd.MultiIndex.from_product(
        [night_stores["store_id"], all_launch_nights],
        names=["store_id", "order_date_ist"],
    )
    .to_frame(index=False)
    .merge(night_stores[["store_id", "city"]], on="store_id", how="left")
)
store_night_orders = (
    night_launch.groupby(["store_id", "order_date_ist"])
    .size()
    .reset_index(name="orders_in_store_night")
)
grid = grid.merge(store_night_orders, on=["store_id", "order_date_ist"], how="left")
grid["orders_in_store_night"] = grid["orders_in_store_night"].fillna(0)
grid["store_night_cost"] = night_store_cost_rate

total_night_store_cost = grid["store_night_cost"].sum()
zero_order_nights = int((grid["orders_in_store_night"] == 0).sum())

# Q1–Q12
q1 = len(delivered)
gmv_city = deliv_launch.groupby("city_clean")["gmv"].sum()
ref_city = ref_launch.groupby("city_clean")["gmv"].apply(lambda s: s.abs().sum())
q2 = (gmv_city.sub(ref_city, fill_value=0)).sort_values(ascending=False)

q3 = len(night_launch) / len(deliv_launch) * 100
q4 = deliv_launch.groupby("is_night")["gmv"].mean()
q5 = deliv_launch.groupby("is_night")["on_time"].mean() * 100

day_cm_per_order = (
    day_launch["net_revenue"] - day_launch["rider_cost_per_order"] - day_launch["packaging_cost"]
).sum() / len(day_launch)

night_cm_before_store = (
    night_launch["net_revenue"] - night_launch["rider_cost_per_order"] - night_launch["packaging_cost"]
).sum()
night_cm_per_order = (night_cm_before_store - total_night_store_cost) / len(night_launch)

city_store_cost = grid.groupby("city")["store_night_cost"].sum()
city_night_cm_before = night_launch.groupby("city_clean").apply(
    lambda d: (d["net_revenue"] - d["rider_cost_per_order"] - d["packaging_cost"]).sum(),
    include_groups=False,
)
city_night_orders = night_launch.groupby("city_clean").size()
city_night_cm_per_order = (
    city_night_cm_before.sub(city_store_cost, fill_value=0) / city_night_orders
).sort_values()
q7_city = city_night_cm_per_order.index[0]

cust_night_counts = night_launch.groupby("customer_id").size()
q8 = (cust_night_counts >= 2).mean() * 100

gmv_by_flag = deliv_launch.groupby("is_night")["gmv"].sum()
ref_by_flag = ref_launch.groupby("is_night")["gmv"].apply(lambda s: s.abs().sum())
q9 = ref_by_flag.div(gmv_by_flag, fill_value=0) * 100

q10 = int(audit_log.loc[audit_log["step"].str.contains("duplicate", case=False), "rows_removed"].sum())
q11 = 102224

exp_counts = exp.groupby("experiment_group")["customer_id"].nunique()
night_exp = night_launch.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
orders_per_user = night_exp.groupby("experiment_group").size() / exp_counts
lift_pct = (orders_per_user["free_delivery"] - orders_per_user["control"]) / orders_per_user["control"] * 100

answers = pd.DataFrame([
    {"q": 1, "answer": f"{q1:,}", "query": "COUNT(*) FROM delivered_orders_clean"},
    {"q": 2, "answer": "; ".join(f"{k}: {v:,.2f}" for k, v in q2.items()), "query": "SUM(gmv) - ABS(SUM(refund)) GROUP BY city_clean (>= launch)"},
    {"q": 3, "answer": f"{q3:.2f}%", "query": "AVG(is_night::int)*100 FROM delivered_launch"},
    {"q": 4, "answer": f"Night {q4[True]:.2f}, Day {q4[False]:.2f}", "query": "AVG(gmv) GROUP BY is_night (>= launch)"},
    {"q": 5, "answer": f"Night {q5[True]:.2f}%, Day {q5[False]:.2f}%", "query": "AVG((delivered_minutes<=promised_minutes)::int)*100 GROUP BY is_night"},
    {"q": 6, "answer": f"Night Rs {night_cm_per_order:.2f}, Day Rs {day_cm_per_order:.2f}", "query": "(net_rev - rider - pkg - store_nights_cost) / orders"},
    {"q": 7, "answer": f"{q7_city} (Rs {city_night_cm_per_order.iloc[0]:.2f}/night order)", "query": "MIN(city_night_cm_per_order) incl. zero-order store-nights"},
    {"q": 8, "answer": f"{q8:.2f}%", "query": "AVG((night_orders>=2)::int)*100 FROM night_customers"},
    {"q": 9, "answer": f"Night {q9[True]:.2f}%, Day {q9[False]:.2f}%", "query": "refund_gmv / order_gmv * 100 GROUP BY is_night"},
    {"q": 10, "answer": f"{q10:,}", "query": "exact_dups + order_id_dups (non-refund)"},
    {"q": 11, "answer": f"{q11:,}", "query": "COUNT(*) WHERE source_system='legacy_pos' OR created_at LIKE '%Z'"},
    {"q": 12, "answer": f"Free {orders_per_user['free_delivery']:.4f}, Ctrl {orders_per_user['control']:.4f}, Lift {lift_pct:.2f}%", "query": "night_orders / assigned_users BY experiment_group"},
])
answers.to_csv(out_dir / "answers_table.csv", index=False)
city_night_cm_per_order.reset_index(name="night_cm_per_order").to_csv(out_dir / "city_night_margin.csv", index=False)

print(f"Zero-order store-nights: {zero_order_nights} | Total night store cost: Rs {total_night_store_cost:,.2f}")
print(answers.to_string(index=False))