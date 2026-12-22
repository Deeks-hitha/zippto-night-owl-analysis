import json
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl Dashboard",
    page_icon="🌙",
    layout="wide",
)

st.markdown(
    """
    <style>
        .block-container { padding-top: 1.35rem; padding-bottom: 2.2rem; }
        div[data-testid="stMetric"] {
            background-color: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 12px 14px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
        }
        div[data-testid="stMetric"] label {
            color: #475569;
            font-weight: 600;
        }
        section[data-testid="stSidebar"] {
            border-right: 1px solid #e2e8f0;
            background-color: #f8fafc;
        }
        .verdict-box {
            background: linear-gradient(90deg, #eff6ff 0%, #f8fafc 100%);
            border-left: 4px solid #1d4ed8;
            border-top: 1px solid #dbeafe;
            border-right: 1px solid #dbeafe;
            border-bottom: 1px solid #dbeafe;
            border-radius: 10px;
            padding: 12px 16px;
            margin: 0.4rem 0 1rem 0;
            color: #0f172a;
            font-size: 0.95rem;
        }
        .neg-card div[data-testid="stMetric"] {
            background-color: #fef2f2;
            border-color: #fecaca;
        }
        .pos-card div[data-testid="stMetric"] {
            background-color: #f0fdf4;
            border-color: #bbf7d0;
        }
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
    df["cm_before_store"] = (
        df["net_revenue"] - df["rider_cost_per_order"] - cost_sheet["packaging_cost_per_order"]
    )

    ref["is_night"] = ref["created_at_ist"].dt.hour.between(0, 3)
    ref["hour_band"] = np.where(ref["is_night"], "Night (00-04 IST)", "Day (04-24 IST)")
    ref["week_num"] = ((ref["created_at_ist"] - launch_ts).dt.days // 7) + 1

    return df, ref, audit, stores, cost_sheet, answers, exp_summary, exp_weekly


df, ref, audit, stores, cost_sheet, answers, exp_summary, exp_weekly = load_data()

# Header + Executive Verdict
st.title("Zippto Night Owl — Unit Economics & Experiment Dashboard")
st.caption("Post-launch window: since 28 Sep 2026 00:00 IST | Cleaned delivered orders | Public GitHub & CFO Memo linked")
st.markdown(
    """
    <div class="verdict-box">
        <strong>Executive Verdict:</strong> Pause blanket night free-delivery. Night orders are
        <strong>-Rs 21.52/order</strong> vs. <strong>+Rs 97.17</strong> day (Hyderabad worst at
        <strong>-Rs 52.14/night order</strong>). Free delivery lifted night orders/user
        <strong>+14.85%</strong>, but margin before store cost dropped <strong>-30.96%</strong> and
        Week 8 lift decayed to <strong>-0.03%</strong>.
    </div>
    """,
    unsafe_allow_html=True,
)

# Sidebar filters + Reset Filters button
cities = sorted(df["city_clean"].dropna().unique().tolist())
bands = ["Night (00-04 IST)", "Day (04-24 IST)"]
weeks = sorted(df["week_num"].dropna().unique().tolist())
groups = sorted(df["experiment_group"].dropna().unique().tolist())

st.sidebar.header("Filters")
if st.sidebar.button("Reset Filters", use_container_width=True):
    st.session_state["sel_cities"] = cities
    st.session_state["sel_bands"] = bands
    st.session_state["sel_weeks"] = weeks
    st.session_state["sel_groups"] = groups
    st.rerun()

sel_cities = st.sidebar.multiselect("City", cities, default=cities, key="sel_cities")
sel_bands = st.sidebar.multiselect("Hour Band", bands, default=bands, key="sel_bands")
sel_weeks = st.sidebar.multiselect("Week", weeks, default=weeks, key="sel_weeks")
sel_groups = st.sidebar.multiselect("Experiment Group", groups, default=groups, key="sel_groups")

st.sidebar.markdown("---")
st.sidebar.caption(
    f"Fixed night store cost: Rs {cost_sheet['night_store_cost_per_store_per_night_inr']:,.0f} / store-night"
)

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

if f_df.empty:
    st.warning("No orders match the current filter selection. Click **Reset Filters** in the sidebar.")
    st.stop()

# Allocate fixed night store cost (Rs 2,300 / night-enabled store / night) for selected cities & weeks
night_stores = stores[stores["night_enabled"] == True]
selected_stores = night_stores[night_stores["city"].isin(sel_cities)]
all_dates = sorted(df["order_date_ist"].unique())
selected_dates = [
    d for d in all_dates if (((pd.Timestamp(d) - pd.Timestamp("2026-09-28")).days // 7) + 1) in sel_weeks
]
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

margin_wrapper = st.container()
with margin_wrapper:
    cls = "neg-card" if cm_per_order < 0 else "pos-card"
    st.markdown(f'<div class="{cls}">', unsafe_allow_html=True)
    c4.metric("Margin / Order", f"Rs {cm_per_order:,.2f}", help="Includes allocated night store cost")
    st.markdown("</div>", unsafe_allow_html=True)

c5.metric("Night Repeat %", f"{repeat_rate:.2f}%")
c6.metric("On-Time %", f"{on_time_pct:.2f}%")

tab1, tab2, tab3, tab4 = st.tabs(
    ["Overview & Drill-Down", "12 Questions", "Experiment & Novelty", "Data Quality"]
)

with tab1:
    st.subheader("City Drill-Down")
    top_l, top_r = st.columns([2, 1])
    with top_l:
        drill_city = st.selectbox("Inspect city", ["All Selected"] + sel_cities)
    d_df = f_df if drill_city == "All Selected" else f_df[f_df["city_clean"] == drill_city]

    city_tbl = (
        d_df.groupby(["city_clean", "hour_band"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            aov=("gmv", "mean"),
            on_time_pct=("on_time", lambda s: s.mean() * 100),
            cm_before_store=("cm_before_store", "sum"),
        )
        .sort_values(["city_clean", "hour_band"])
    )

    st.dataframe(
        city_tbl,
        use_container_width=True,
        hide_index=True,
        column_config={
            "city_clean": "City",
            "hour_band": "Hour Band",
            "orders": st.column_config.NumberColumn("Orders", format="%d"),
            "gmv": st.column_config.NumberColumn("GMV (Rs)", format="%.2f"),
            "aov": st.column_config.NumberColumn("AOV (Rs)", format="%.2f"),
            "on_time_pct": st.column_config.NumberColumn("On-Time %", format="%.2f%%"),
            "cm_before_store": st.column_config.NumberColumn("CM Before Store (Rs)", format="%.2f"),
        },
    )

    with top_r:
        st.write("")
        st.write("")
        st.download_button(
            label="Download Filtered Drill-Down CSV",
            data=city_tbl.round(2).to_csv(index=False).encode("utf-8"),
            file_name="zippto_city_drilldown_filtered.csv",
            mime="text/csv",
            use_container_width=True,
        )

    st.subheader("Hourly Orders & Margin Before Store Cost")
    hourly = d_df.groupby("hour_ist", as_index=False).agg(
        orders=("order_id", "count"),
        cm_before_store=("cm_before_store", "mean"),
    )
    ch1, ch2 = st.columns(2)
    with ch1:
        st.caption("Orders by Hour (IST)")
        st.bar_chart(hourly.set_index("hour_ist")["orders"], height=280)
    with ch2:
        st.caption("Avg CM Before Store Cost by Hour (Rs)")
        st.line_chart(hourly.set_index("hour_ist")["cm_before_store"], height=280)

    st.caption(
        f"Refunded GMV in selection: Rs {f_ref['gmv'].abs().sum():,.2f} | "
        f"Allocated night store cost: Rs {night_store_cost_total:,.2f}"
    )

with tab2:
    st.subheader("12 Business Questions — Verified Answer Table")
    st.dataframe(answers, use_container_width=True, hide_index=True)
    st.download_button(
        "Download 12 Questions CSV",
        data=answers.to_csv(index=False).encode("utf-8"),
        file_name="answers_table.csv",
        mime="text/csv",
    )

with tab3:
    st.subheader("Experiment Summary (Intent-to-Treat)")
    st.dataframe(exp_summary, use_container_width=True, hide_index=True)
    st.subheader("Weekly Night Orders / User Lift (%)")
    st.line_chart(exp_weekly.set_index("week_since_launch")["lift_pct"], height=300)
    st.download_button(
        "Download Weekly Experiment CSV",
        data=exp_weekly.to_csv(index=False).encode("utf-8"),
        file_name="experiment_weekly.csv",
        mime="text/csv",
    )

with tab4:
    st.subheader("Cleaning Audit Log (Before & After)")
    st.dataframe(audit, use_container_width=True, hide_index=True)
    st.download_button(
        "Download Audit Log CSV",
        data=audit.to_csv(index=False).encode("utf-8"),
        file_name="cleaning_audit_log.csv",
        mime="text/csv",
    )