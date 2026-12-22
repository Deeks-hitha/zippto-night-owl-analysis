import json
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl Dashboard", layout="wide")

st.markdown(
    """
    <style>
        .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
        div[data-testid="stMetric"] {
            background-color: #ffffff;
            border: 1px solid #e6e8ec;
            border-radius: 10px;
            padding: 10px 10px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }
        section[data-testid="stSidebar"] { border-right: 1px solid #e6e8ec; }
    </style>
    """,
    unsafe_allow_html=True,
)

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
CLEAN_DIR = ROOT / "data" / "clean"
OUT_DIR = ROOT / "outputs"


@st.cache_data
def load_data():
    delivered = pd.read_csv(CLEAN_DIR / "delivered_orders_clean.csv")
    refunds = pd.read_csv(CLEAN_DIR / "refund_rows_clean.csv")
    audit = pd.read_csv(CLEAN_DIR / "cleaning_audit_log.csv")
    stores = pd.read_csv(RAW_DIR / "stores.csv")
    exp = pd.read_csv(RAW_DIR / "experiment_assignment.csv")
    rider_cost = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")
    with open(RAW_DIR / "cost_sheet.json") as f:
        cost_sheet = json.load(f)

    answers = pd.read_csv(OUT_DIR / "answers_table.csv")
    exp_summary = pd.read_csv(OUT_DIR / "experiment_summary.csv")
    exp_weekly = pd.read_csv(OUT_DIR / "experiment_weekly.csv")

    delivered["created_at_ist"] = pd.to_datetime(delivered["created_at_ist"])
    delivered["order_date_ist"] = pd.to_datetime(delivered["order_date_ist"]).dt.date
    refunds["created_at_ist"] = pd.to_datetime(refunds["created_at_ist"])
    refunds["order_date_ist"] = refunds["created_at_ist"].dt.date

    launch_ts = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
    df = delivered[delivered["created_at_ist"] >= launch_ts].copy()
    ref = refunds[refunds["created_at_ist"] >= launch_ts].copy()

    df = df.merge(rider_cost, left_on="hour_ist", right_on="hour", how="left").drop(columns=["hour"])
    df = df.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
    df["experiment_group"] = df["experiment_group"].fillna("unassigned")

    df["hour_band"] = np.where(df["is_night"], "Night (00-04 IST)", "Day (04-24 IST)")
    df["week_num"] = ((df["created_at_ist"] - launch_ts).dt.days // 7) + 1
    df["on_time"] = df["delivered_minutes"] <= df["promised_minutes"]
    df["net_revenue"] = (
        cost_sheet["gross_margin_on_goods"] * (df["gmv"] - df["discount"]) + df["delivery_fee"]
    )
    df["cm_before_store"] = df["net_revenue"] - df["rider_cost_per_order"] - cost_sheet["packaging_cost_per_order"]

    ref["is_night"] = ref["created_at_ist"].dt.hour.between(0, 3)
    ref["hour_band"] = np.where(ref["is_night"], "Night (00-04 IST)", "Day (04-24 IST)")
    ref["week_num"] = ((ref["created_at_ist"] - launch_ts).dt.days // 7) + 1

    return df, ref, audit, stores, cost_sheet, answers, exp_summary, exp_weekly


df, ref, audit, stores, cost_sheet, answers, exp_summary, exp_weekly = load_data()

st.title("Zippto Night Owl — Unit Economics & Experiment Dashboard")
st.caption("Post-launch window: since 28 Sep 2026 00:00 IST | Cleaned delivered orders")
st.info(
    "**Executive Verdict:** Pause blanket night free-delivery. Night orders are **-Rs 21.52/order** vs. **+Rs 97.17** day "
    "(Hyderabad worst at **-Rs 52.14/night order**). Free delivery lifted night orders/user **+14.85%**, but margin before "
    "store cost dropped **-30.96%** and Week 8 lift decayed to **-0.03%**."
)

# Sidebar filters + Reset Filters button
cities = sorted(df["city_clean"].dropna().unique().tolist())
bands = ["Night (00-04 IST)", "Day (04-24 IST)"]
weeks = sorted(df["week_num"].dropna().unique().tolist())
groups = sorted(df["experiment_group"].dropna().unique().tolist())

st.sidebar.header("Filters")
if st.sidebar.button("Reset Filters", width="stretch"):
    st.session_state["sel_cities"] = cities
    st.session_state["sel_bands"] = bands
    st.session_state["sel_weeks"] = weeks
    st.session_state["sel_groups"] = groups
    st.rerun()

sel_cities = st.sidebar.multiselect("City", cities, default=cities, key="sel_cities")
sel_bands = st.sidebar.multiselect("Hour Band", bands, default=bands, key="sel_bands")
sel_weeks = st.sidebar.multiselect("Week", weeks, default=weeks, key="sel_weeks")
sel_groups = st.sidebar.multiselect("Experiment Group", groups, default=groups, key="sel_groups")

f_df = df[
    df["city_clean"].isin(sel_cities)
    & df["hour_band"].isin(sel_bands)
    & df["week_num"].isin(sel_weeks)
    & df["experiment_group"].isin(sel_groups)
].copy()

f_ref = ref[
    ref["city_clean"].isin(sel_cities)
    & ref["hour_band"].isin(sel_bands)
    & ref["week_num"].isin(sel_weeks)
].copy()

# Allocate fixed night store cost (Rs 2,300 / night-enabled store / night) for selected cities & weeks
night_stores = stores[stores["night_enabled"] == True]
selected_stores = night_stores[night_stores["city"].isin(sel_cities)]
all_dates = sorted(df["order_date_ist"].unique())
selected_dates = [d for d in all_dates if (((pd.Timestamp(d) - pd.Timestamp("2026-09-28")).days // 7) + 1) in sel_weeks]
night_store_cost_total = (
    len(selected_stores) * len(selected_dates) * cost_sheet["night_store_cost_per_store_per_night_inr"]
    if "Night (00-04 IST)" in sel_bands
    else 0.0
)

orders_cnt = len(f_df)
gmv_total = f_df["gmv"].sum()
aov = f_df["gmv"].mean() if orders_cnt else 0.0
on_time_pct = f_df["on_time"].mean() * 100 if orders_cnt else 0.0

cust_counts = f_df[f_df["is_night"]].groupby("customer_id").size()
repeat_rate = (cust_counts >= 2).mean() * 100 if len(cust_counts) else 0.0

cm_total = f_df["cm_before_store"].sum() - night_store_cost_total
cm_per_order = cm_total / orders_cnt if orders_cnt else 0.0

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Orders", f"{orders_cnt:,}")
c2.metric("GMV", f"₹{gmv_total / 1e7:.2f}Cr", help=f"Exact GMV: Rs {gmv_total:,.2f}")
c3.metric("AOV (Rs)", f"{aov:,.2f}")
c4.metric("Margin / Order", f"Rs {cm_per_order:,.2f}")
c5.metric("Night Repeat %", f"{repeat_rate:.2f}%")
c6.metric("On-Time %", f"{on_time_pct:.2f}%")

tab1, tab2, tab3, tab4 = st.tabs(["Overview & Drill-Down", "12 Questions", "Experiment & Novelty", "Data Quality"])

with tab1:
    st.subheader("City Drill-Down")
    drill_city = st.selectbox("Inspect city", ["All Selected"] + sel_cities)
    d_df = f_df if drill_city == "All Selected" else f_df[f_df["city_clean"] == drill_city]

    city_tbl = (
        f_df.groupby(["city_clean", "hour_band"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            aov=("gmv", "mean"),
            on_time_pct=("on_time", lambda s: s.mean() * 100),
            cm_before_store=("cm_before_store", "sum"),
        )
    )
    city_tbl_rounded = city_tbl.round(2)
    st.dataframe(city_tbl_rounded, width="stretch")

    st.download_button(
        label="Download Filtered Drill-Down CSV",
        data=city_tbl_rounded.to_csv(index=False).encode("utf-8"),
        file_name="zippto_city_drilldown_filtered.csv",
        mime="text/csv",
    )

    st.subheader("Hourly Orders & Margin Before Store Cost")
    hourly = d_df.groupby("hour_ist", as_index=False).agg(orders=("order_id", "count"), cm_before_store=("cm_before_store", "mean"))
    st.bar_chart(hourly.set_index("hour_ist")["orders"])
    st.line_chart(hourly.set_index("hour_ist")["cm_before_store"])

    st.caption(f"Refunded GMV in selection: Rs {f_ref['gmv'].abs().sum():,.2f} | Allocated night store cost: Rs {night_store_cost_total:,.2f}")

with tab2:
    st.dataframe(answers, width="stretch")

with tab3:
    st.subheader("Experiment Summary (Intent-to-Treat)")
    st.dataframe(exp_summary, width="stretch")
    st.subheader("Weekly Night Orders / User Lift (%)")
    st.line_chart(exp_weekly.set_index("week_since_launch")["lift_pct"])

with tab4:
    st.dataframe(audit, width="stretch")