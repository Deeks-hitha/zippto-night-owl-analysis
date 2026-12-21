import pandas as pd
import numpy as np
from pathlib import Path

raw_dir = Path("data/raw")
out_dir = Path("data/clean")
out_dir.mkdir(parents=True, exist_ok=True)

orders = pd.read_csv(raw_dir / "orders.csv")
print("=== RAW DATA ===")
print("Raw rows:", len(orders))
print("\nRaw status counts:\n", orders["status"].value_counts(dropna=False))
print("\nRaw source_system counts:\n", orders["source_system"].value_counts(dropna=False))
print("\nRaw is_test counts:\n", orders["is_test"].value_counts(dropna=False))
print("\nRaw city spellings:\n", orders["city"].value_counts(dropna=False))

audit_log = []
def log_step(step, before, after, note):
    audit_log.append({"step": step, "rows_before": before, "rows_after": after, "rows_removed": before - after, "note": note})

# Q11: Count raw rows with timestamps in UTC (legacy_pos / ends with Z)
utc_mask = orders["source_system"].eq("legacy_pos") | orders["created_at"].astype(str).str.endswith("Z")
raw_utc_rows = int(utc_mask.sum())
print(f"\n>>> Q11 (Raw UTC rows): {raw_utc_rows}")

# Normalize timestamps to IST (Asia/Kolkata)
ts_ist = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns, Asia/Kolkata]")
ts_ist.loc[utc_mask] = pd.to_datetime(orders.loc[utc_mask, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata")
ts_ist.loc[~utc_mask] = pd.to_datetime(orders.loc[~utc_mask, "created_at"]).dt.tz_localize("Asia/Kolkata")
orders["created_at_ist"] = ts_ist
orders["order_date_ist"] = orders["created_at_ist"].dt.date
orders["hour_ist"] = orders["created_at_ist"].dt.hour
orders["is_night"] = orders["hour_ist"].between(0, 3)  # 00:00 to 03:59:59 IST

# Standardize city spellings
city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai", "mum": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram", "ggn": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
orders["city_clean"] = orders["city"].astype(str).str.strip().str.lower().map(city_map).fillna(orders["city"].astype(str).str.strip().str.title())
print("\nCleaned city spellings:\n", orders["city_clean"].value_counts(dropna=False))

# Step 1: Drop exact duplicate rows & duplicate order_ids (keep first)
# Note: Separate REFUNDED rows first so we don't drop a valid refund row if it shares order_id
is_refund = orders["status"].eq("REFUNDED") | (orders["gmv"] < 0)
refund_rows = orders[is_refund].copy()
main_orders = orders[~is_refund].copy()

before = len(main_orders)
exact_dups = int(main_orders.duplicated().sum())
main_orders = main_orders.drop_duplicates()
log_step("Exact duplicate rows (non-refund)", before, len(main_orders), f"Removed {exact_dups} exact duplicates")

before = len(main_orders)
id_dups = int(main_orders.duplicated(subset=["order_id"]).sum())
main_orders = main_orders.drop_duplicates(subset=["order_id"], keep="first")
log_step("Duplicate order_id rows (non-refund)", before, len(main_orders), f"Removed {id_dups} duplicate order_ids")

q10_total_dups = exact_dups + id_dups
print(f"\n>>> Q10 (Duplicate order rows removed): {q10_total_dups} (exact={exact_dups}, order_id={id_dups})")

# Step 2: Remove test orders
before = len(main_orders)
main_orders = main_orders[~main_orders["is_test"].fillna(False)].copy()
log_step("Remove test orders (is_test=True)", before, len(main_orders), "Excluded test accounts/orders")

# Step 3: Filter to DELIVERED orders for analysis base (Q1)
before = len(main_orders)
delivered = main_orders[main_orders["status"].eq("DELIVERED")].copy()
log_step("Keep DELIVERED orders only", before, len(delivered), "Excluded non-delivered statuses")

print(f"\n>>> Q1 (Cleaned delivered orders, all 16 weeks): {len(delivered)}")

# Deduplicate refund rows safely and save both
refund_rows = refund_rows.drop_duplicates()
delivered.to_csv(out_dir / "delivered_orders_clean.csv", index=False)
refund_rows.to_csv(out_dir / "refund_rows_clean.csv", index=False)
pd.DataFrame(audit_log).to_csv(out_dir / "cleaning_audit_log.csv", index=False)

print("\n=== CLEANING AUDIT LOG ===")
print(pd.DataFrame(audit_log).to_string(index=False))
print("\nSaved cleaned files to data/clean/!")
