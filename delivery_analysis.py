import pandas as pd
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.ticker import PercentFormatter
from pathlib import Path

orders = pd.read_csv("data/raw/olist_orders_dataset.csv")
customers = pd.read_csv("data/raw/olist_customers_dataset.csv", usecols=["customer_id", "customer_state"])

is_delivered = orders["order_status"] == "delivered"
delivered = orders[is_delivered].copy()

actual = "order_delivered_customer_date"
promised = "order_estimated_delivery_date"

delivered[actual] = pd.to_datetime(delivered[actual], errors="coerce")
delivered[promised] = pd.to_datetime(delivered[promised], errors="coerce")
eligible = delivered.dropna(subset=[actual, promised])

actual_day = eligible[actual].dt.normalize()
promised_day = eligible[promised].dt.normalize()

is_late = actual_day > promised_day
eligible_late = eligible.assign(is_late=is_late)

late_orders = is_late.sum()
eligible_orders = len(eligible)
late_pct = late_orders / eligible_orders * 100

result = eligible_late.merge(
    customers,
    on="customer_id",
    how="left",
    validate="many_to_one",
)

by_state = result.groupby("customer_state", as_index=False).agg(
    total_orders=("customer_state", "size"),
    late_orders=("is_late", "sum"),
)

by_state["late_pct"] = by_state["late_orders"] / by_state["total_orders"] * 100

top3 = by_state.sort_values("late_orders", ascending=False).head(3)
print(top3.round({"late_pct": 2}).to_string(index=False))
print(f"Опоздали {late_orders} из {eligible_orders} заказов ({late_pct:.2f}%)")
print("Исключено из-за дат:", len(delivered) - eligible_orders)

top3_orders = result.loc[
    result["customer_state"].isin(top3["customer_state"])
].copy()

top3_orders["purchase_month"] = pd.to_datetime(
    top3_orders["order_purchase_timestamp"], errors="coerce"
).dt.to_period("M")

by_month = top3_orders.groupby(
    ["customer_state", "purchase_month"],
    as_index=False,
    dropna=False,
).agg(
    total_orders=("is_late", "size"),
    late_orders=("is_late", "sum"),
)

by_month["late_pct"] = by_month["late_orders"] / by_month["total_orders"] * 100

# print(by_month.round({"late_pct": 2}).to_string(index=False))

export_path = Path("data/processed/delivery_by_state_month.csv")
export_path.parent.mkdir(parents=True, exist_ok=True)

datalens_data = by_month.assign(
    purchase_month=by_month["purchase_month"].dt.to_timestamp()
)

datalens_data[
    ["customer_state", "purchase_month", "total_orders", "late_orders"]
].to_csv(export_path, index=False, date_format="%Y-%m-%d")

approved = "order_approved_at"
carrier = "order_delivered_carrier_date"

stage_orders = top3_orders.copy()
stage_orders[approved] = pd.to_datetime(stage_orders[approved], errors="coerce")
stage_orders[carrier] = pd.to_datetime(stage_orders[carrier], errors="coerce")

stage_orders = stage_orders.dropna(subset=[approved, carrier, actual])

dates_in_order = (
    (stage_orders[approved] <= stage_orders[carrier])
    & (stage_orders[carrier] <= stage_orders[actual])
)
stage_orders = stage_orders.loc[dates_in_order].copy()

stage_orders["days_to_carrier"] = (
    stage_orders[carrier] - stage_orders[approved]
) / pd.Timedelta(days=1)

stage_orders["days_after_carrier"] = (
    stage_orders[actual] - stage_orders[carrier]
) / pd.Timedelta(days=1)

by_stage = stage_orders.groupby(["customer_state", "is_late"], as_index=False).agg(
    total_orders=("order_id", "size"),
    median_days_to_carrier=("days_to_carrier", "median"),
    median_days_after_carrier=("days_after_carrier", "median"),
)

print(by_stage.round(2).to_string(index=False))

median_columns = ["median_days_to_carrier", "median_days_after_carrier"]
on_time_stages = by_stage.loc[~by_stage["is_late"]].set_index("customer_state")
late_stages = by_stage.loc[by_stage["is_late"]].set_index("customer_state")

median_gap = late_stages[median_columns] - on_time_stages[median_columns]

print("\nРазница медиан в днях (опоздавшие минус своевременные)")
print(median_gap.round(2).to_string())

reviews = pd.read_csv(
    "data/raw/olist_order_reviews_dataset.csv",
    usecols=["order_id", "review_score", "review_answer_timestamp"],
)

reviews["review_answer_timestamp"] = pd.to_datetime(
    reviews["review_answer_timestamp"], errors="coerce"
)

latest_reviews = (
    reviews.sort_values(
        "review_answer_timestamp", kind="stable", na_position="first"
    )
    .drop_duplicates(subset="order_id", keep="last")
)

orders_with_reviews = result.merge(
    latest_reviews[["order_id", "review_score"]],
    on="order_id",
    how="left",
    validate="one_to_one",
)

orders_with_reviews["is_low_score"] = orders_with_reviews["review_score"].isin([1, 2])

by_review = orders_with_reviews.groupby("is_late").agg(
    total_orders=("order_id", "size"),
    rated_orders=("review_score", "count"),
    low_score_orders=("is_low_score", "sum"),
)

by_review["rated_pct"] = by_review["rated_orders"] / by_review["total_orders"] * 100
by_review["low_score_pct"] = (
    by_review["low_score_orders"] / by_review["rated_orders"] * 100
)

gap_pp = (
    by_review.loc[True, "low_score_pct"]
    - by_review.loc[False, "low_score_pct"]
)

print(by_review.round(2).to_string())
print(f"\nРазница долей оценок 1–2 (опоздавшие минус своевременные) {gap_pp:+.2f} п. п.")

chart_data = by_month.assign(
    month=by_month["purchase_month"].dt.to_timestamp()
)
chart_data = chart_data.loc[
    chart_data["month"].between(
        pd.Timestamp("2017-01-01"),
        pd.Timestamp("2018-08-01"),
    )
]

sns.set_theme(style="whitegrid")
fig, ax = plt.subplots(figsize=(11, 5))

sns.lineplot(
    data=chart_data,
    x="month",
    y="late_pct",
    hue="customer_state",
    hue_order=["SP", "RJ", "MG"],
    palette="colorblind",
    marker="o",
    ax=ax,
)

ax.set(
    title="Доля опозданий по штатам · январь 2017 — август 2018",
    xlabel="Месяц оформления заказа",
    ylabel="Доля опозданий",
)
ax.set_ylim(bottom=0)
ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%m.%Y"))
ax.yaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
ax.legend(title="Штат")

fig.tight_layout()
fig.savefig("monthly_late_deliveries.png", dpi=180)
plt.show()