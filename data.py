"""
Data loading, merging, cleaning, and promotional-lift analysis for the
Retail Category & Promotional Performance Dashboard.

Source: Kaggle "Walmart Recruiting - Store Sales Forecasting" dataset
(train.csv, features.csv, stores.csv). No Streamlit imports live here on
purpose -- this module is pure pandas so it can be tested and reused
independently of the UI layer in app.py.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import numpy as np
import pandas as pd

MARKDOWN_COLS = ["MarkDown1", "MarkDown2", "MarkDown3", "MarkDown4", "MarkDown5"]

DEFAULT_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def load_raw_data(data_dir: str = DEFAULT_DATA_DIR) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load the three source CSVs from data_dir."""
    train = pd.read_csv(os.path.join(data_dir, "train.csv"))
    features = pd.read_csv(os.path.join(data_dir, "features.csv"))
    stores = pd.read_csv(os.path.join(data_dir, "stores.csv"))
    return train, features, stores


def merge_and_clean(train: pd.DataFrame, features: pd.DataFrame, stores: pd.DataFrame) -> pd.DataFrame:
    """
    Merge train + features (on Store, Date) + stores (on Store), then clean
    and validate the result:
      - parse dates
      - drop the duplicate IsHoliday column produced by the merge
      - fill missing MarkDown1-5 with 0 (no promotion running that week --
        these are NaN in the source data before markdowns began in Nov 2011)
      - drop rows with missing Weekly_Sales, Store, Dept, or Date (required keys)
      - de-duplicate on (Store, Dept, Date)
    """
    train = train.copy()
    features = features.copy()

    train["Date"] = pd.to_datetime(train["Date"])
    features["Date"] = pd.to_datetime(features["Date"])

    merged = train.merge(
        features,
        on=["Store", "Date"],
        how="left",
        suffixes=("", "_feat"),
    )
    # train.csv and features.csv both carry IsHoliday; they agree on overlapping
    # weeks, so keep the train.csv version and drop the merge duplicate.
    if "IsHoliday_feat" in merged.columns:
        merged = merged.drop(columns=["IsHoliday_feat"])

    merged = merged.merge(stores, on="Store", how="left")

    merged[MARKDOWN_COLS] = merged[MARKDOWN_COLS].fillna(0.0)
    merged[MARKDOWN_COLS] = merged[MARKDOWN_COLS].clip(lower=0.0)

    merged = merged.dropna(subset=["Store", "Dept", "Date", "Weekly_Sales"])
    merged = merged.drop_duplicates(subset=["Store", "Dept", "Date"])

    merged["IsHoliday"] = merged["IsHoliday"].astype(bool)
    merged["Store"] = merged["Store"].astype(int)
    merged["Dept"] = merged["Dept"].astype(int)

    merged["HasMarkdown"] = (merged[MARKDOWN_COLS].sum(axis=1) > 0)
    merged["PromoWeek"] = merged["HasMarkdown"] | merged["IsHoliday"]

    merged = merged.sort_values(["Store", "Dept", "Date"]).reset_index(drop=True)
    return merged


def load_merged_dataset(data_dir: str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    """Convenience wrapper: load raw CSVs and return the cleaned, merged frame."""
    train, features, stores = load_raw_data(data_dir)
    return merge_and_clean(train, features, stores)


def filter_dataset(
    df: pd.DataFrame,
    stores: list[int] | None = None,
    depts: list[int] | None = None,
    date_range: tuple[pd.Timestamp, pd.Timestamp] | None = None,
) -> pd.DataFrame:
    """Apply sidebar filters (store, department, date range) to the merged dataset."""
    out = df
    if stores:
        out = out[out["Store"].isin(stores)]
    if depts:
        out = out[out["Dept"].isin(depts)]
    if date_range:
        start, end = date_range
        out = out[(out["Date"] >= pd.Timestamp(start)) & (out["Date"] <= pd.Timestamp(end))]
    return out


def weekly_sales_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate Weekly_Sales by Date, Store, Dept for a trend line chart."""
    return (
        df.groupby(["Date", "Store", "Dept"], as_index=False)["Weekly_Sales"]
        .sum()
        .sort_values("Date")
    )


@dataclass
class LiftThresholds:
    strong_positive: float = 15.0
    mild_positive: float = 5.0
    mild_negative: float = -5.0


def promotional_lift_by_dept(
    df: pd.DataFrame, min_weeks: int = 10, min_avg_sales: float = 100.0
) -> pd.DataFrame:
    """
    Compare average Weekly_Sales during promo weeks (markdown active OR
    holiday week) vs. non-promo weeks, by department.

    Departments with fewer than min_weeks observations in either bucket, or
    with overall average weekly sales below min_avg_sales, are excluded --
    a handful of departments in this dataset have near-zero or even negative
    average sales (return-heavy or nearly-empty categories), which produces
    wild, meaningless percentage swings rather than a real signal.

    Returns columns: Dept, avg_promo_sales, avg_non_promo_sales,
    lift_pct, n_promo_weeks, n_non_promo_weeks
    """
    grouped = (
        df.groupby(["Dept", "PromoWeek"])["Weekly_Sales"]
        .agg(["mean", "count"])
        .reset_index()
    )

    promo = grouped[grouped["PromoWeek"]].set_index("Dept")[["mean", "count"]]
    promo.columns = ["avg_promo_sales", "n_promo_weeks"]

    non_promo = grouped[~grouped["PromoWeek"]].set_index("Dept")[["mean", "count"]]
    non_promo.columns = ["avg_non_promo_sales", "n_non_promo_weeks"]

    lift = promo.join(non_promo, how="inner").reset_index()
    lift = lift[(lift["n_promo_weeks"] >= min_weeks) & (lift["n_non_promo_weeks"] >= min_weeks)]
    lift = lift[
        (lift["avg_promo_sales"] >= min_avg_sales) & (lift["avg_non_promo_sales"] >= min_avg_sales)
    ]

    lift["lift_pct"] = (
        (lift["avg_promo_sales"] - lift["avg_non_promo_sales"]) / lift["avg_non_promo_sales"]
    ) * 100

    return lift.sort_values("lift_pct", ascending=False).reset_index(drop=True)


def top_bottom_departments(lift_df: pd.DataFrame, n: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split the lift table into the top-n and bottom-n departments by lift_pct."""
    ranked = lift_df.sort_values("lift_pct", ascending=False)
    top = ranked.head(n)
    bottom = ranked.tail(n).sort_values("lift_pct")
    return top, bottom


def generate_insight(row: pd.Series, thresholds: LiftThresholds = LiftThresholds()) -> str:
    """Auto-generate a plain-English insight sentence for one department's lift row."""
    dept = int(row["Dept"])
    lift = row["lift_pct"]

    if lift >= thresholds.strong_positive:
        return (
            f"Dept {dept} shows a {lift:.0f}% lift during markdown/holiday weeks "
            f"(${row['avg_promo_sales']:,.0f} vs ${row['avg_non_promo_sales']:,.0f} avg weekly sales) "
            f"-- prioritize promo timing and inventory here."
        )
    if lift >= thresholds.mild_positive:
        return (
            f"Dept {dept} sees a modest {lift:.0f}% sales lift during promo weeks -- "
            f"markdowns help but aren't a major driver; consider testing deeper discounts."
        )
    if lift > thresholds.mild_negative:
        return (
            f"Dept {dept} shows roughly flat performance ({lift:+.0f}%) between promo and "
            f"non-promo weeks -- markdowns may not be moving the needle for this category."
        )
    return (
        f"Dept {dept} sells {abs(lift):.0f}% less on average during markdown/holiday weeks -- "
        f"investigate whether promotions here are cannibalizing full-price sales or "
        f"mistimed against demand."
    )


def generate_all_insights(lift_df: pd.DataFrame) -> pd.DataFrame:
    """Attach an 'insight' text column to every row of the lift table."""
    out = lift_df.copy()
    out["insight"] = out.apply(generate_insight, axis=1)
    return out
