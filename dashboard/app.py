import json
from pathlib import Path
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl — Executive Dashboard",
    page_icon="🌙",
    layout="wide",
)

# Consistent navy/blue analytical palette + softer sidebar filter chips
st.markdown(
    """
    <style>
        .block-container { padding-top: 1.25rem; padding-bottom: 2.2rem; }
        h1, h2, h3 { color: #0f172a; letter-spacing: -0.01em; }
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
            font-size: 0.82rem;
        }
        section[data-testid="stSidebar"] {
            border-right: 1px solid #e2e8f0;
            background-color: #f8fafc;
        }
        /* Soften multiselect pills from red to calm slate-blue */
        span[data-baseweb="tag"] {
            background-color: #dbeafe !important;
            color: #1e3a8a !important;
            border: 1px solid #bfdbfe !important;
            font-weight: 500;
        }
        span[data-baseweb="tag"] span[role="presentation"] {
            color: #1e40af !important;
        }
        .verdict-card {
            background: linear-gradient(90deg, #eff6ff 0%, #f8fafc 100%);
            border-left: 5px solid #1d4ed8;
            border: 1px solid #dbeafe;
            border-left-width: 5px;
            border-radius: 10px;
            padding: 14px 18px;
            margin: 0.35rem 0 1rem 0;
            color: #0f172a;
        }
        .verdict-pills {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-top: 8px;
        }
        .pill-neg {
            background: #fee2e2;
            color: #991b1b;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.84rem;
            font-weight: 600;
        }
        .pill-pos {
            background: #dcfce7;
            color: #166534;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.84rem;
            font-weight: 600;
        }
        .pill-warn {
            background: #fef3c7;
            color: #92400e;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.84rem;
            font-weight: 600;
        }
        .insight-box {
            background-color: #f8fafc;
            border-left: 4px solid #0284c7;
            border-radius: 6px;
            padding: 10px 14px;
            margin-top: 8px;
            font-size: 0.9rem;
            color: #1e293b;
        }
        .freshness-bar {
            font-size: 0.82rem;
            color: #475569;
            margin-bottom: 0.6rem;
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

# Header + Data freshness strip
st.title("Zippto Night Owl — Unit Economics & Experiment Dashboard")
max_date = df["order_date_ist"].max()
st.markdown(
    f'<div class="freshness-bar">'
    f'<b>Window:</b> Post-launch (28 Sep 2026 – {max_date})  |  '
    f'<b>Scope:</b> Cleaned delivered orders  |  '
    f'<b>Audit:</b> 3,579 duplicates removed · 102,224 UTC→IST rows · 900 test orders excluded'
    f'</div>',
    unsafe_allow_html=True,
)

# Structured Executive Verdict (30-second business decision)
st.markdown(
    """
    <div class="verdict-card">
        <strong>Executive Decision: Pause blanket night free-delivery immediately (starting with Hyderabad).</strong>
        Night delivery lifts frequency temporarily, but low AOV and high fixed store costs erase profitability.
        <div class="verdict-pills">
            <span class="pill-neg">Night CM: -Rs 21.52 / order</span>
            <span class="pill-pos">Day CM: +Rs 97.17 / order</span>
            <span class="pill-neg">Hyderabad Night: -Rs 52.14 / order</span>
            <span class="pill-warn">Free-Delivery Lift: +14.85% freq | -30.96% margin</span>
            <span class="pill-neg">Week 8 Novelty Lift: -0.03%</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Sidebar filters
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
    f"**Cost Inputs**\n"
    f"- Gross margin: {cost_sheet['gross_margin_on_goods']*100:.0f}%\n"
    f"- Packaging: Rs {cost_sheet['packaging_cost_per_order']}/order\n"
    f"- Night store cost: Rs {cost_sheet['night_store_cost_per_store_per_night_inr']:,.0f}/store-night"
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
    st.warning("No orders match your current filters. Click **Reset Filters** in the sidebar.")
    st.stop()

# Allocate fixed night store cost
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

# Real share context for KPI cards (derived from current selection)
night_share_pct = (f_df["is_night"].mean() * 100) if orders_cnt else 0.0
refund_gmv = f_ref["gmv"].abs().sum()
refund_pct = (refund_gmv / gmv_total * 100) if gmv_total else 0.0

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Orders", f"{orders_cnt:,}", f"{night_share_pct:.1f}% night share", delta_color="off")
c2.metric("GMV", f"₹{gmv_total / 1e7:.2f}Cr", help=f"Exact GMV: Rs {gmv_total:,.2f}")
c3.metric("AOV (Rs)", f"{aov:,.2f}", f"Refund rate {refund_pct:.2f}%", delta_color="off")
c4.metric(
    "Margin / Order",
    f"Rs {cm_per_order:,.2f}",
    "Profitable" if cm_per_order >= 0 else "Loss-making",
    delta_color="normal" if cm_per_order >= 0 else "inverse",
    help="Includes allocated Rs 2,300/store-night fixed cost when Night band is selected",
)
c5.metric("Night Repeat %", f"{repeat_rate:.2f}%", "2+ night orders", delta_color="off")
c6.metric("On-Time %", f"{on_time_pct:.2f}%", "vs promised mins", delta_color="off")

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
    city_tbl["cm_per_order_pre_store"] = city_tbl["cm_before_store"] / city_tbl["orders"]

    def color_margin(val):
        if val < 0:
            return "background-color: #fee2e2; color: #991b1b; font-weight: 600;"
        return "background-color: #dcfce7; color: #166534; font-weight: 600;"

    styled_city = (
        city_tbl.style.format(
            {
                "orders": "{:,.0f}",
                "gmv": "₹{:,.0f}",
                "aov": "₹{:,.2f}",
                "on_time_pct": "{:.2f}%",
                "cm_before_store": "₹{:,.0f}",
                "cm_per_order_pre_store": "₹{:,.2f}",
            }
        )
        .map(color_margin, subset=["cm_before_store", "cm_per_order_pre_store"])
    )

    st.dataframe(styled_city, use_container_width=True, hide_index=True)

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

    # Visual City Comparison (Night vs Day)
    city_chart = (
        alt.Chart(city_tbl)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X("city_clean:N", title="City", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("cm_per_order_pre_store:Q", title="CM Before Store Cost / Order (Rs)"),
            xOffset="hour_band:N",
            color=alt.Color(
                "hour_band:N",
                title="Hour Band",
                scale=alt.Scale(domain=["Night (00-04 IST)", "Day (04-24 IST)"], range=["#1e3a8a", "#60a5fa"]),
            ),
            tooltip=[
                alt.Tooltip("city_clean:N", title="City"),
                alt.Tooltip("hour_band:N", title="Band"),
                alt.Tooltip("orders:Q", title="Orders", format=","),
                alt.Tooltip("aov:Q", title="AOV (Rs)", format=",.2f"),
                alt.Tooltip("cm_per_order_pre_store:Q", title="CM/Order (Rs)", format=",.2f"),
            ],
        )
        .properties(height=260, title="City Comparison: Pre-Store Contribution Margin per Order (Night vs. Day)")
    )
    st.altair_chart(city_chart, use_container_width=True)

    # Hourly Orders & Margin Analysis (Altair with horizontal labels, markers, tooltips, boundary line)
    st.subheader("Hourly Orders & Margin Before Store Cost")
    hourly = d_df.groupby("hour_ist", as_index=False).agg(
        orders=("order_id", "count"),
        cm_before_store=("cm_before_store", "mean"),
    )
    peak_threshold = hourly["orders"].quantile(0.75)
    hourly["is_peak"] = hourly["orders"] >= peak_threshold

    ch1, ch2 = st.columns(2)
    with ch1:
        orders_bar = (
            alt.Chart(hourly)
            .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
            .encode(
                x=alt.X("hour_ist:O", title="Hour of Day (IST)", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("orders:Q", title="Orders", axis=alt.Axis(format="~s")),
                color=alt.condition(
                    alt.datum.is_peak,
                    alt.value("#1d4ed8"),
                    alt.value("#93c5fd"),
                ),
                tooltip=[
                    alt.Tooltip("hour_ist:O", title="Hour (IST)"),
                    alt.Tooltip("orders:Q", title="Orders", format=","),
                ],
            )
            .properties(height=300, title="Orders by Hour (IST) — Peak Hours Highlighted")
        )
        st.altair_chart(orders_bar, use_container_width=True)

    with ch2:
        base_line = alt.Chart(hourly).encode(
            x=alt.X("hour_ist:O", title="Hour of Day (IST)", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("cm_before_store:Q", title="Avg CM Before Store (Rs)"),
            tooltip=[
                alt.Tooltip("hour_ist:O", title="Hour (IST)"),
                alt.Tooltip("cm_before_store:Q", title="Avg CM / Order (Rs)", format=",.2f"),
                alt.Tooltip("orders:Q", title="Orders", format=","),
            ],
        )
        margin_line = base_line.mark_line(color="#0f766e", strokeWidth=2.5) + base_line.mark_point(
            color="#0f766e", filled=True, size=55
        )
        zero_rule = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="#dc2626").encode(y="y:Q")
        st.altair_chart(
            (margin_line + zero_rule).properties(
                height=300, title="Avg Pre-Store Margin per Order by Hour (IST)"
            ),
            use_container_width=True,
        )

    st.markdown(
        '<div class="insight-box">'
        '<b>Key Insight:</b> Order volume peaks during evening hours while late-night (00:00–03:59 IST) runs at lower AOV '
        'and must also absorb <b>Rs 2,300/store-night</b> in fixed store costs. Avoid expanding blanket free delivery until '
        'unit economics turn positive in high-drag cities (especially <b>Hyderabad</b>).'
        '</div>',
        unsafe_allow_html=True,
    )

    st.caption(
        f"Refunded GMV in selection: Rs {refund_gmv:,.2f} | "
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
    st.subheader("Weekly Night Orders / User Lift (%) — Novelty Decay Check")
    wk_base = alt.Chart(exp_weekly).encode(
        x=alt.X("week_since_launch:O", title="Week Since Launch", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("lift_pct:Q", title="Orders / User Lift (%)"),
        tooltip=[
            alt.Tooltip("week_since_launch:O", title="Week"),
            alt.Tooltip("lift_pct:Q", title="Lift (%)", format=".2f"),
        ],
    )
    wk_zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="#dc2626").encode(y="y:Q")
    st.altair_chart(
        (wk_base.mark_line(color="#1d4ed8", strokeWidth=2.5) + wk_base.mark_point(color="#1d4ed8", size=70) + wk_zero).properties(
            height=300
        ),
        use_container_width=True,
    )
    st.markdown(
        '<div class="insight-box">'
        '<b>Novelty Effect Confirmed:</b> Lift spiked at <b>+36.57% in Week 1</b>, faded rapidly through Weeks 2–7, '
        'and hit <b>-0.03% by Week 8</b>—showing free delivery did not create a durable habit.'
        '</div>',
        unsafe_allow_html=True,
    )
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