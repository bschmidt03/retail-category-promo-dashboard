"""
Retail Category & Promotional Performance Dashboard -- Streamlit UI layer.

All data loading / cleaning / analysis logic lives in data.py; this file is
responsible only for filters, layout, and charts.
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import data as data_lib

# Categorical palette (fixed order -- never cycled/reassigned by filter state)
CATEGORICAL = ["#2a78d6", "#1baf7a", "#eda100", "#008300", "#4a3aa7", "#e34948", "#e87ba4", "#eb6834"]
GOOD = "#0ca30c"
CRITICAL = "#d03b3b"
MUTED = "#898781"
GRIDLINE = "#e1e0d9"

st.set_page_config(
    page_title="Retail Category & Promotional Performance Dashboard",
    layout="wide",
)


@st.cache_data(show_spinner="Loading and merging Walmart store sales data...")
def get_merged_data() -> pd.DataFrame:
    return data_lib.load_merged_dataset()


def apply_chart_theme(fig: go.Figure) -> go.Figure:
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="system-ui, -apple-system, 'Segoe UI', sans-serif"),
        margin=dict(l=10, r=10, t=40, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )
    fig.update_xaxes(gridcolor=GRIDLINE, zeroline=False)
    fig.update_yaxes(gridcolor=GRIDLINE, zeroline=False)
    return fig


df = get_merged_data()

st.title("Retail Category & Promotional Performance Dashboard")
st.caption(
    "Store-level and department-level sales analysis built on the Kaggle "
    "\"Walmart Recruiting - Store Sales Forecasting\" dataset -- weekly sales, "
    "markdowns, and holiday effects across 45 stores and 81 departments."
)

# ---------------------------------------------------------------------------
# Sidebar filters
# ---------------------------------------------------------------------------
st.sidebar.header("Filters")

store_options = sorted(df["Store"].unique().tolist())
dept_options = sorted(df["Dept"].unique().tolist())
min_date, max_date = df["Date"].min().date(), df["Date"].max().date()

selected_stores = st.sidebar.multiselect(
    "Store", options=store_options, default=[], placeholder="All stores"
)
selected_depts = st.sidebar.multiselect(
    "Department", options=dept_options, default=[], placeholder="All departments"
)
date_range = st.sidebar.date_input(
    "Date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)
if len(date_range) != 2:
    date_range = (min_date, max_date)

filtered = data_lib.filter_dataset(
    df,
    stores=selected_stores or None,
    depts=selected_depts or None,
    date_range=date_range,
)

if filtered.empty:
    st.warning("No data matches the selected filters. Adjust the store, department, or date range.")
    st.stop()

# ---------------------------------------------------------------------------
# KPI row
# ---------------------------------------------------------------------------
def format_compact_dollars(value: float) -> str:
    if abs(value) >= 1e9:
        return f"${value / 1e9:.2f}B"
    if abs(value) >= 1e6:
        return f"${value / 1e6:.1f}M"
    if abs(value) >= 1e3:
        return f"${value / 1e3:.1f}K"
    return f"${value:,.0f}"


total_sales = filtered["Weekly_Sales"].sum()
avg_weekly_sales = filtered.groupby("Date")["Weekly_Sales"].sum().mean()
promo_share = filtered["PromoWeek"].mean() * 100
n_depts = filtered["Dept"].nunique()

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Weekly Sales (filtered)", format_compact_dollars(total_sales))
k2.metric("Avg Sales per Week", format_compact_dollars(avg_weekly_sales))
k3.metric("Share of Promo/Holiday Weeks", f"{promo_share:.0f}%")
k4.metric("Departments in View", f"{n_depts}")

st.divider()

# ---------------------------------------------------------------------------
# Weekly sales trend
# ---------------------------------------------------------------------------
st.subheader("Weekly Sales Trend")

MAX_TREND_SERIES = 8
trend = data_lib.weekly_sales_trend(filtered)

fig_trend = go.Figure()
if selected_depts and len(selected_depts) <= MAX_TREND_SERIES:
    by_dept = trend.groupby(["Date", "Dept"], as_index=False)["Weekly_Sales"].sum()
    for i, dept in enumerate(sorted(by_dept["Dept"].unique())):
        series = by_dept[by_dept["Dept"] == dept].sort_values("Date")
        fig_trend.add_trace(
            go.Scatter(
                x=series["Date"],
                y=series["Weekly_Sales"],
                mode="lines",
                name=f"Dept {dept}",
                line=dict(color=CATEGORICAL[i % len(CATEGORICAL)], width=2),
            )
        )
    chart_title = "Total weekly sales by selected department"
else:
    by_date = trend.groupby("Date", as_index=False)["Weekly_Sales"].sum().sort_values("Date")
    fig_trend.add_trace(
        go.Scatter(
            x=by_date["Date"],
            y=by_date["Weekly_Sales"],
            mode="lines",
            name="Total sales",
            line=dict(color=CATEGORICAL[0], width=2),
            showlegend=False,
        )
    )
    scope = f"{len(selected_depts)} selected departments" if selected_depts else "all departments"
    chart_title = f"Total weekly sales across {scope}"
    if selected_depts and len(selected_depts) > MAX_TREND_SERIES:
        st.caption(
            f"Showing an aggregate total -- select {MAX_TREND_SERIES} or fewer departments "
            "to break the trend out by department."
        )

st.markdown(f"**{chart_title}**")
fig_trend.update_layout(yaxis_title="Weekly Sales ($)", xaxis_title=None, height=420)
st.plotly_chart(apply_chart_theme(fig_trend), use_container_width=True)

st.divider()

# ---------------------------------------------------------------------------
# Promotional lift analysis
# ---------------------------------------------------------------------------
st.subheader("Promotional Lift by Department")
st.caption(
    "Lift compares average weekly sales during markdown-active or holiday weeks "
    "against all other weeks, for each department. Departments with fewer than "
    "10 weeks of data in either bucket, or under $100 average weekly sales, are "
    "excluded as too thin to draw a reliable comparison."
)

lift_df = data_lib.promotional_lift_by_dept(filtered)

if lift_df.empty:
    st.info("Not enough data in the current filter selection to compute promotional lift.")
else:
    top5, bottom5 = data_lib.top_bottom_departments(lift_df, n=5)

    def lift_bar(chart_df: pd.DataFrame, title: str, color: str) -> go.Figure:
        ordered = chart_df.sort_values("lift_pct")
        values = ordered["lift_pct"]
        low, high = min(0, values.min()), max(0, values.max())
        span = high - low or 1
        fig = go.Figure(
            go.Bar(
                x=values,
                y=[f"Dept {d}" for d in ordered["Dept"]],
                orientation="h",
                marker_color=color,
                text=[f"{v:+.1f}%" for v in values],
                textposition="outside",
                cliponaxis=False,
            )
        )
        # pad both sides so outside-positioned labels never clip or collide
        # with the y-axis category labels, regardless of which direction
        # (positive or negative) the bars extend.
        fig.update_layout(
            title=title,
            xaxis_title="Sales lift during promo weeks",
            xaxis_range=[low - span * 0.3, high + span * 0.3],
            height=280,
        )
        return fig

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(apply_chart_theme(lift_bar(top5, "Top 5 Departments by Promo Lift", GOOD)), use_container_width=True)
    with c2:
        st.plotly_chart(apply_chart_theme(lift_bar(bottom5, "Bottom 5 Departments by Promo Lift", CRITICAL)), use_container_width=True)

    st.divider()

    # -----------------------------------------------------------------------
    # Auto-generated insights
    # -----------------------------------------------------------------------
    st.subheader("Auto-Generated Insights")

    insights_df = data_lib.generate_all_insights(lift_df)

    st.markdown("**Top opportunities:**")
    for _, row in insights_df.head(3).iterrows():
        st.markdown(f"- {row['insight']}")

    st.markdown("**Watch list:**")
    for _, row in insights_df.tail(3).sort_values("lift_pct").iterrows():
        st.markdown(f"- {row['insight']}")

    with st.expander(f"View all {len(insights_df)} departments (lift table + insights)"):
        display_df = insights_df[
            ["Dept", "lift_pct", "avg_promo_sales", "avg_non_promo_sales", "n_promo_weeks", "n_non_promo_weeks", "insight"]
        ].rename(
            columns={
                "lift_pct": "Lift %",
                "avg_promo_sales": "Avg Promo Sales ($)",
                "avg_non_promo_sales": "Avg Non-Promo Sales ($)",
                "n_promo_weeks": "# Promo Weeks",
                "n_non_promo_weeks": "# Non-Promo Weeks",
                "insight": "Insight",
            }
        )
        st.dataframe(
            display_df.style.format(
                {
                    "Lift %": "{:+.1f}%",
                    "Avg Promo Sales ($)": "${:,.0f}",
                    "Avg Non-Promo Sales ($)": "${:,.0f}",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

st.divider()
with st.expander("View underlying filtered data"):
    st.dataframe(
        filtered[
            ["Store", "Dept", "Date", "Weekly_Sales", "IsHoliday", "HasMarkdown", "PromoWeek", "Type", "Size"]
        ].sort_values(["Store", "Dept", "Date"]),
        use_container_width=True,
        hide_index=True,
    )

st.caption(
    "Data: Kaggle \"Walmart Recruiting - Store Sales Forecasting\" dataset "
    "(train.csv, features.csv, stores.csv), 2010-02-05 to 2012-11-01."
)
