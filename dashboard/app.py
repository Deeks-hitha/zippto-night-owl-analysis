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

# Consistent navy/blue analytical palette + aggressive override for red filter chips & active tabs
st.markdown(
    """
    <style>
        :root {
            --primary-color: #24478F;
        }
        .block-container { padding-top: 1.3rem; padding-bottom: 4.5rem; }
        h1, h2, h3 { color: #0f172a; letter-spacing: -0.01em; }
        div[data-testid="stMetric"] {
            background-color: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 12px 12px;
            min-height: 118px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
        }
        div[data-testid="stMetric"] label {
            color: #475569;
            font-weight: 600;
            font-size: 0.82rem;
        }
        div[data-testid="stMetric"] [data-testid="stMetricDelta"] {
            white-space: normal !important;
            overflow: visible !important;
            text-overflow: clip !important;
            font-size: 0.76rem !important;
            line-height: 1.25 !important;
        }
        section[data-testid="stSidebar"] {
            border-right: 1px solid #e2e8f0;
            background-color: #f8fafc;
        }
        /* Force calm slate-blue sidebar multiselect chips (overrides theme red) */
        section[data-testid="stSidebar"] [data-testid="stMultiSelect"] span[data-baseweb="tag"],
        section[data-testid="stSidebar"] [data-baseweb="tag"],
        section[data-testid="stSidebar"] div[data-baseweb="select"] span[class*="tag"],
        div[data-testid="stMultiSelect"] [data-baseweb="tag"] {
            background-color: #dbeafe !important;
            background: #dbeafe !important;
            color: #1e3a8a !important;
            border: 1px solid #93c5fd !important;
            border-radius: 6px !important;
            font-weight: 500 !important;
        }
        section[data-testid="stSidebar"] [data-testid="stMultiSelect"] span[data-baseweb="tag"] span,
        section[data-testid="stSidebar"] [data-baseweb="tag"] span,
        section[data-testid="stSidebar"] [data-baseweb="tag"] svg,
        div[data-testid="stMultiSelect"] [data-baseweb="tag"] svg {
            color: #1e3a8a !important;
            fill: #1e3a8a !important;
        }
        section[data-testid="stSidebar"] [data-baseweb="tag"]:hover,
        div[data-testid="stMultiSelect"] [data-baseweb="tag"]:hover {
            background-color: #bfdbfe !important;
            border-color: #60a5fa !important;
        }
        /* Consistent tab styling (no red highlight) */
        button[data-baseweb="tab"] {
            color: #475569 !important;
            font-weight: 600 !important;
        }
        button[data-baseweb="tab"][aria-selected="true"] {
            color: #24478F !important;
        }
        div[data-testid="tab-highlight"] {
            background-color: #24478F !important;
        }
        .verdict-card {
            background: linear-gradient(90deg, #eff6ff 0%, #f8fafc 100%);
            border: 1px solid #dbeafe;
            border-left: 5px solid #24478F;
            border-radius: 10px;
            padding: 14px 18px;
            margin: 0.35rem 0 1.1rem 0;
            color: #0f172a;
        }
        .verdict-sub {
            margin-top: 4px;
            color: #334155;
            font-size: 0.92rem;
        }
        .verdict-pills {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-top: 10px;
        }
        .pill-neg {
            background: #FEE2E2;
            color: #991b1b;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 600;
        }
        .pill-pos {
            background: #DCFCE7;
            color: #166534;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 600;
        }
        .pill-warn {
            background: #fef3c7;
            color: #92400e;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 600;
        }
        .insight-box {
            background-color: #F8FAFC;
            border: 1px solid #e2e8f0;
            border-left: 4px solid #24478F;
            border-radius: 8px;
            padding: 12px 16px;
            margin-top: 14px;
            margin-bottom: 28px;
            font-size: 0.92rem;
            color: #1e293b;
        }
        .section-spacer { height: 28px; }
        .freshness-bar {
            font-size: 0.83rem;
            color: #475569;
            margin-bottom: 0.65rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
CLEAN_DIR = ROOT / "data" / "clean"
OUT_DIR = ROOT / "outputs"

QUESTION_LABELS = {
    1: "How many delivered orders were recorded?",
    2: "Which city generated the highest net GMV?",
    3: "What is the night order share?",
    4: "What is the night vs. day AOV?",
    5: "Which period has better on-time delivery?",
    6: "What is the night vs. day net CM per order?",
    7: "Which city has the weakest night unit economics?",
    8: "What is the night repeat order rate?",
    9: "How do night vs. day refund rates compare?",
    10: "How many duplicate records were removed?",
    11: "How many raw rows have timestamps in UTC?",
    12: "Experiment: night orders per assigned user in the free-delivery and control groups since launch, and the % lift.",
}

QUESTION_NOTES = {
    1: "Post-launch delivered volume after cleaning.",
    2: "Net of refunds across active launch cities.",
    3: "Share of orders placed between 00:00–03:59 IST.",
    4: "Lower basket size at night compresses margin.",
    5: "Higher on-time rate at night reflects lower congestion.",
    6: "Fixed store costs flip night profitability negative.",
    7: "Prioritize pausing blanket free delivery here first.",
    8: "Customers with 2+ night orders in the window.",
    9: "Higher refund drag compounds night losses.",
    10: "Exact and order-level non-refund duplicates dropped.",
    11: "Raw rows with UTC timestamps requiring IST conversion.",
    12: "Free 0.7467 vs Control 0.6501 (+14.85% lift); Week 8 decays to -0.03%.",
}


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

# Concise Executive Decision + Supporting Explanation
st.markdown(
    """
    <div class="verdict-card">
        <div><strong>Decision:</strong> Pause blanket night free-delivery immediately, starting with Hyderabad.</div>
        <div class="verdict-sub">
            Free delivery briefly boosted night order frequency (+14.85%), but low late-night AOV, higher refunds,
            and Rs 2,300/store-night fixed costs turn night economics negative while novelty lift decays to -0.03% by Week 8.
        </div>
        <div class="verdict-pills">
            <span class="pill-neg">Night CM: -Rs 21.52/order</span>
            <span class="pill-pos">Day CM: +Rs 97.17/order</span>
            <span class="pill-neg">Hyderabad Night: -Rs 52.14/order</span>
            <span class="pill-warn">Freq Lift: +14.85% | Margin: -30.96%</span>
            <span class="pill-neg">Week 8 Lift: -0.03%</span>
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

night_share_pct = (f_df["is_night"].mean() * 100) if orders_cnt else 0.0
refund_gmv = f_ref["gmv"].abs().sum()
refund_pct = (refund_gmv / gmv_total * 100) if gmv_total else 0.0

night_aov = f_df.loc[f_df["is_night"], "gmv"].mean() if f_df["is_night"].any() else np.nan
day_aov = f_df.loc[~f_df["is_night"], "gmv"].mean() if (~f_df["is_night"]).any() else np.nan
aov_ctx = (
    f"N: ₹{night_aov:.0f} | D: ₹{day_aov:.0f}"
    if (not np.isnan(night_aov) and not np.isnan(day_aov))
    else f"Refund {refund_pct:.1f}%"
)

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Orders", f"{orders_cnt:,}", f"Night: {night_share_pct:.1f}%", delta_color="off", help="Delivered post-launch orders in current selection.")
c2.metric("GMV", f"₹{gmv_total / 1e7:.2f} Cr", f"Refund: {refund_pct:.1f}%", delta_color="off", help=f"Gross Merchandise Value (exact: ₹{gmv_total:,.2f}).")
c3.metric("AOV (₹)", f"₹{aov:,.2f}", aov_ctx, delta_color="off", help="Average Order Value = GMV / Orders (N = Night, D = Day).")
c4.metric(
    "Net CM / Order",
    f"₹{cm_per_order:,.2f}",
    "Target: ≥ ₹0" if cm_per_order >= 0 else "Below ₹0",
    delta_color="normal" if cm_per_order >= 0 else "inverse",
    help="Post-store Contribution Margin per order (includes allocated ₹2,300/store-night fixed cost when Night band is selected).",
)
c5.metric("Night Repeat %", f"{repeat_rate:.2f}%", "≥ 2 night orders", delta_color="off", help="Share of night customers with 2+ night orders.")
c6.metric("On-Time %", f"{on_time_pct:.2f}%", "≤ promised mins", delta_color="off", help="Orders delivered at or before promised minutes.")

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

    city_tbl_display = city_tbl.rename(
        columns={
            "city_clean": "City",
            "hour_band": "Hour Band",
            "orders": "Orders",
            "gmv": "GMV (₹)",
            "aov": "AOV (₹)",
            "on_time_pct": "On-Time (%)",
            "cm_before_store": "CM Before Store Cost (₹)",
            "cm_per_order_pre_store": "CM / Order Before Store Cost (₹)",
        }
    )

    def color_margin_3state(val):
        if pd.isna(val):
            return ""
        if val < -1.0:
            return "background-color: #FEE2E2; color: #991b1b; font-weight: 600;"
        if val > 1.0:
            return "background-color: #DCFCE7; color: #166534; font-weight: 600;"
        return "background-color: #f1f5f9; color: #334155; font-weight: 500;"

    styled_city = (
        city_tbl_display.style.format(
            {
                "Orders": "{:,.0f}",
                "GMV (₹)": "₹{:,.0f}",
                "AOV (₹)": "₹{:,.2f}",
                "On-Time (%)": "{:.2f}%",
                "CM Before Store Cost (₹)": "₹{:,.0f}",
                "CM / Order Before Store Cost (₹)": "₹{:,.2f}",
            }
        )
        .map(color_margin_3state, subset=["CM Before Store Cost (₹)", "CM / Order Before Store Cost (₹)"])
    )

    st.dataframe(styled_city, use_container_width=True, hide_index=True)
    st.caption(
        "Table shows pre-store Contribution Margin (before ₹2,300/store-night fixed cost); top KPI shows post-store Net CM / Order."
    )

    with top_r:
        st.write("")
        st.write("")
        st.download_button(
            label="Download Filtered Drill-Down CSV",
            data=city_tbl_display.round(2).to_csv(index=False).encode("utf-8"),
            file_name="zippto_city_drilldown_filtered.csv",
            mime="text/csv",
            use_container_width=True,
        )

    st.markdown('<div class="section-spacer"></div>', unsafe_allow_html=True)

    # City-wise CM per Order: Night vs Day
    city_chart_df = city_tbl.copy()
    city_chart_df["label"] = city_chart_df["cm_per_order_pre_store"].map(lambda v: f"₹{v:,.0f}")
    city_base = alt.Chart(city_chart_df).encode(
        x=alt.X("city_clean:N", title="City", axis=alt.Axis(labelAngle=0)),
        xOffset="hour_band:N",
        color=alt.Color(
            "hour_band:N",
            title="Hour Band",
            legend=alt.Legend(orient="top", direction="horizontal"),
            scale=alt.Scale(domain=["Night (00-04 IST)", "Day (04-24 IST)"], range=["#24478F", "#60A5FA"]),
        ),
    )
    city_bars = city_base.mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        y=alt.Y("cm_per_order_pre_store:Q", title="CM / Order Before Store Cost (₹)"),
        tooltip=[
            alt.Tooltip("city_clean:N", title="City"),
            alt.Tooltip("hour_band:N", title="Hour Band"),
            alt.Tooltip("orders:Q", title="Orders", format=","),
            alt.Tooltip("aov:Q", title="AOV (₹)", format=",.2f"),
            alt.Tooltip("cm_per_order_pre_store:Q", title="CM / Order Before Store (₹)", format=",.2f"),
        ],
    )
    city_labels = city_base.mark_text(dy=-8, fontSize=11, fontWeight="bold", color="#0f172a").encode(
        y=alt.Y("cm_per_order_pre_store:Q"),
        text="label:N",
    )
    st.altair_chart(
        (city_bars + city_labels).properties(
            height=320,
            padding={"top": 12, "bottom": 12, "left": 8, "right": 8},
            title="City-wise CM per Order: Night vs Day (Before Store Cost)",
        ),
        use_container_width=True,
    )

    st.markdown('<div style="height: 14px;"></div>', unsafe_allow_html=True)

    st.subheader("Hourly Orders & Margin Before Store Cost")
    full_hours = pd.DataFrame({"hour_ist": list(range(24))})
    hourly_raw = d_df.groupby("hour_ist", as_index=False).agg(
        orders=("order_id", "count"),
        cm_before_store=("cm_before_store", "mean"),
    )
    hourly = full_hours.merge(hourly_raw, on="hour_ist", how="left")
    hourly["orders_filled"] = hourly["orders"].fillna(0)
    hourly["is_missing"] = hourly["orders"].isna() | (hourly["orders"] == 0)

    non_zero_orders = hourly.loc[~hourly["is_missing"], "orders"]
    peak_threshold = non_zero_orders.quantile(0.80) if len(non_zero_orders) else np.inf
    hourly["is_peak"] = (~hourly["is_missing"]) & (hourly["orders"] >= peak_threshold)
    hourly["bar_color"] = np.where(
        hourly["is_missing"],
        "#e2e8f0",
        np.where(hourly["is_peak"], "#24478F", "#60A5FA"),
    )

    missing_hours = hourly.loc[hourly["is_missing"], "hour_ist"].tolist()

    ch1, ch2 = st.columns(2)
    with ch1:
        orders_bar = (
            alt.Chart(hourly)
            .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
            .encode(
                x=alt.X("hour_ist:O", title="Hour of Day (IST)", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("orders_filled:Q", title="Orders", axis=alt.Axis(format="~s")),
                color=alt.Color("bar_color:N", scale=None),
                tooltip=[
                    alt.Tooltip("hour_ist:O", title="Hour (IST)"),
                    alt.Tooltip("orders_filled:Q", title="Orders", format=","),
                    alt.Tooltip("is_missing:N", title="Missing / Zero Orders"),
                ],
            )
            .properties(height=300, title="Orders by Hour (IST) — Top 20% Peak Highlighted")
        )
        st.altair_chart(orders_bar, use_container_width=True)

    with ch2:
        hourly_line = hourly.copy()
        hourly_line.loc[hourly_line["is_missing"], "cm_before_store"] = np.nan
        base_line = alt.Chart(hourly_line).encode(
            x=alt.X("hour_ist:O", title="Hour of Day (IST)", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("cm_before_store:Q", title="Avg CM / Order Before Store (₹)"),
            tooltip=[
                alt.Tooltip("hour_ist:O", title="Hour (IST)"),
                alt.Tooltip("cm_before_store:Q", title="Avg CM / Order (₹)", format=",.2f"),
                alt.Tooltip("orders_filled:Q", title="Orders", format=","),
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

    gap_note = (
        f"No delivered orders observed in hours: {', '.join(map(str, missing_hours))} IST (line breaks at gaps)."
        if missing_hours
        else "All 24 IST hours have observed delivered orders in this filter selection."
    )
    cities_txt = ", ".join(sel_cities) if sel_cities else "None"
    weeks_txt = ", ".join(map(str, sel_weeks)) if sel_weeks else "None"

    st.markdown(
        f'<div class="insight-box">'
        f'<b>Dynamic Insight ({cities_txt} | Weeks {weeks_txt}):</b> '
        f'Selected slice has <b>{orders_cnt:,}</b> orders, <b>₹{aov:,.2f}</b> AOV, and '
        f'<b>₹{cm_per_order:,.2f}</b> net margin/order (after <b>₹{night_store_cost_total:,.0f}</b> allocated night store cost). '
        f'Evening hours drive peak volume, whereas 00:00–03:59 IST carries lower AOV and fixed store overhead. '
        f'{gap_note}'
        f'</div>',
        unsafe_allow_html=True,
    )

    st.caption(
        f"Refunded GMV in selection: ₹{refund_gmv:,.2f} | "
        f"Allocated night store cost: ₹{night_store_cost_total:,.2f}"
    )

with tab2:
    st.subheader("12 Business Questions — Executive Summary")
    q_df = answers.copy()
    q_df["q_num"] = pd.to_numeric(q_df["q"], errors="coerce")
    q_df["Business Question"] = q_df["q_num"].map(QUESTION_LABELS).fillna(q_df["q"].astype(str))
    q_df["Interpretation"] = q_df["q_num"].map(QUESTION_NOTES).fillna("")
    q_display = q_df[["q", "Business Question", "answer", "Interpretation"]].rename(
        columns={"q": "No.", "answer": "Business Answer"}
    )

    # <-- Replace st.dataframe(q_display, ...) with this block -->
    table_html = [
        '<div style="overflow-x:auto; border:1px solid #e2e8f0; border-radius:10px; background:#fff;">',
        '<table style="width:100%; border-collapse:collapse; font-size:0.9rem;">',
        '<thead><tr style="background:#f8fafc; border-bottom:1px solid #e2e8f0; text-align:left;">'
        '<th style="padding:10px 12px; width:6%;">No.</th>'
        '<th style="padding:10px 12px; width:28%;">Business Question</th>'
        '<th style="padding:10px 12px; width:36%;">Business Answer</th>'
        '<th style="padding:10px 12px; width:30%;">Interpretation</th>'
        '</tr></thead><tbody>',
    ]
    for _, r in q_display.iterrows():
        table_html.append(
            '<tr style="border-bottom:1px solid #f1f5f9; vertical-align:top;">'
            f'<td style="padding:10px 12px; white-space:nowrap;">{r["No."]}</td>'
            f'<td style="padding:10px 12px; overflow-wrap:anywhere;">{r["Business Question"]}</td>'
            f'<td style="padding:10px 12px; overflow-wrap:anywhere;">{r["Business Answer"]}</td>'
            f'<td style="padding:10px 12px; overflow-wrap:anywhere;">{r["Interpretation"]}</td>'
            '</tr>'
        )
    table_html.append("</tbody></table></div>")
    st.markdown("".join(table_html), unsafe_allow_html=True)

    if "query" in answers.columns:
        with st.expander("Technical Details — SQL Validation Queries"):
            st.dataframe(answers[["q", "query"]], use_container_width=True, hide_index=True)

    st.download_button(
        "Download 12 Questions CSV",
        data=q_display.to_csv(index=False).encode("utf-8"),
        file_name="business_questions_summary.csv",
        mime="text/csv",
    )

with tab3:
    st.subheader("Experiment Summary (Intent-to-Treat)")
    exp_rows = []
    for _, row in exp_summary.iterrows():
        m = str(row["metric"])
        is_pct = "conversion" in m
        is_inr = any(k in m for k in ["gmv", "aov", "cm"])
        fmt_vals = {}
        for col in ["free_delivery", "control", "diff", "ci95_low", "ci95_high"]:
            val = row[col]
            if pd.isna(val):
                fmt_vals[col] = "—"
            elif is_pct:
                fmt_vals[col] = f"{val * 100:.2f}%"
            elif is_inr:
                fmt_vals[col] = f"₹{val:,.2f}"
            else:
                fmt_vals[col] = f"{val:.3f}"
        p = row["p_value"]
        p_str = f"{p:.2e}" if pd.notna(p) and p < 0.001 else (f"{p:.4f}" if pd.notna(p) else "—")
        lift_str = f"{row['rel_lift_pct']:+.2f}%" if pd.notna(row["rel_lift_pct"]) else "—"
        exp_rows.append(
            {
                "Metric": m,
                "Free Delivery": fmt_vals["free_delivery"],
                "Control": fmt_vals["control"],
                "Difference": fmt_vals["diff"],
                "95% CI Lower": fmt_vals["ci95_low"],
                "95% CI Upper": fmt_vals["ci95_high"],
                "P-value": p_str,
                "Relative Lift (%)": lift_str,
            }
        )

    exp_table = pd.DataFrame(exp_rows)
    sig_metrics = set(exp_summary.loc[exp_summary["p_value"] < 0.05, "metric"])

    def style_exp_rows(row):
        styles = [""] * len(row)
        if row["Metric"] in sig_metrics:
            diff_str = str(row["Difference"])
            tone = (
                "background-color: #FEE2E2; color: #991b1b; font-weight: 600;"
                if "-" in diff_str
                else "background-color: #DCFCE7; color: #166534; font-weight: 600;"
            )
            for idx, col_name in enumerate(row.index):
                if col_name in ("Difference", "Relative Lift (%)"):
                    styles[idx] = tone
        return styles

    st.dataframe(exp_table.style.apply(style_exp_rows, axis=1), use_container_width=True, hide_index=True)

    st.markdown(
        '<div class="insight-box">'
        '<b>Experiment Readout:</b> Night orders/user and GMV/user rose significantly, while pre-store night CM/user '
        'fell significantly (-30.96%). Conversion rate and night AOV showed no statistically significant lift.'
        '</div>',
        unsafe_allow_html=True,
    )

    st.subheader("Weekly Night Orders / User Lift (%) — Novelty Decay Check")
    wk_df = exp_weekly.copy()
    wk_df["lift_label"] = wk_df["lift_pct"].map(lambda v: f"{v:+.2f}%")
    wk_df["point_color"] = np.where(wk_df["week_since_launch"] == 8, "#dc2626", "#24478F")

    wk_base = alt.Chart(wk_df).encode(
        x=alt.X("week_since_launch:O", title="Week Since Launch", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("lift_pct:Q", title="Orders / User Lift (%)"),
        tooltip=[
            alt.Tooltip("week_since_launch:O", title="Week"),
            alt.Tooltip("lift_pct:Q", title="Lift (%)", format=".2f"),
        ],
    )
    wk_zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="#94a3b8").encode(y="y:Q")
    wk_pts = alt.Chart(wk_df).mark_point(filled=True, size=85).encode(
        x=alt.X("week_since_launch:O"),
        y=alt.Y("lift_pct:Q"),
        color=alt.Color("point_color:N", scale=None),
    )
    wk_txt_main = (
        alt.Chart(wk_df[wk_df["week_since_launch"] != 8])
        .mark_text(dy=-12, align="center", fontSize=11, fontWeight="bold", color="#0f172a")
        .encode(
            x=alt.X("week_since_launch:O"),
            y=alt.Y("lift_pct:Q"),
            text="lift_label:N",
        )
    )
    wk_txt_w8 = (
        alt.Chart(wk_df[wk_df["week_since_launch"] == 8])
        .mark_text(dy=-12, dx=-10, align="right", fontSize=11, fontWeight="bold", color="#0f172a")
        .encode(
            x=alt.X("week_since_launch:O"),
            y=alt.Y("lift_pct:Q"),
            text="lift_label:N",
        )
    )
    st.altair_chart(
        (wk_base.mark_line(color="#24478F", strokeWidth=2.5) + wk_pts + wk_txt_main + wk_txt_w8 + wk_zero).properties(
            height=310,
            padding={"top": 12, "bottom": 8, "left": 8, "right": 22},
        ),
        use_container_width=True,
    )
    st.caption("Week 8 is highlighted in red (-0.03% lift), confirming the free-delivery novelty effect faded.")

    st.download_button(
        "Download Weekly Experiment CSV",
        data=exp_weekly.to_csv(index=False).encode("utf-8"),
        file_name="experiment_weekly.csv",
        mime="text/csv",
    )

with tab4:
    st.subheader("Data Quality & Cleaning Audit")
    init_rows = int(audit["rows_before"].iloc[0]) if len(audit) else len(df)
    final_rows = int(audit["rows_after"].iloc[-1]) if len(audit) else len(df)
    dup_rows = int(audit.loc[audit["step"].str.contains("duplicate", case=False, na=False), "rows_removed"].sum())
    test_rows = int(audit.loc[audit["step"].str.contains("test", case=False, na=False), "rows_removed"].sum())

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Initial Records", f"{init_rows:,}")
    k2.metric("Final Delivered Records", f"{final_rows:,}")
    k3.metric("Duplicate Rows Removed", f"{dup_rows:,}")
    k4.metric("Test Orders Excluded", f"{test_rows:,}")

    audit_disp = audit.rename(
        columns={
            "step": "Cleaning Step",
            "rows_before": "Rows Before",
            "rows_after": "Rows After",
            "rows_removed": "Rows Removed",
            "note": "Description",
        }
    )
    st.dataframe(
        audit_disp.style.format(
            {
                "Rows Before": "{:,.0f}",
                "Rows After": "{:,.0f}",
                "Rows Removed": "{:,.0f}",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

    funnel_chart = (
        alt.Chart(audit_disp)
        .mark_bar(cornerRadiusEnd=4, color="#24478F")
        .encode(
            y=alt.Y(
                "Cleaning Step:N",
                sort=None,
                title=None,
                axis=alt.Axis(labelLimit=260),
            ),
            x=alt.X("Rows After:Q", title="Remaining Records", axis=alt.Axis(format=",")),
            tooltip=[
                alt.Tooltip("Cleaning Step:N"),
                alt.Tooltip("Rows Before:Q", format=","),
                alt.Tooltip("Rows After:Q", format=","),
                alt.Tooltip("Rows Removed:Q", format=","),
            ],
        )
        .properties(
            height=210,
            padding={"top": 8, "bottom": 8, "left": 12, "right": 16},
            title="Record Retention Funnel Across Cleaning Steps",
        )
    )
    st.altair_chart(funnel_chart, use_container_width=True)

    st.download_button(
        "Download Audit Log CSV",
        data=audit_disp.to_csv(index=False).encode("utf-8"),
        file_name="cleaning_audit_log_formatted.csv",
        mime="text/csv",
    )