# import duckdb
import pandas as pd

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

print("Всего заказов по штатам:", by_state["total_orders"].sum())
print("Всего опозданий по штатам:", by_state["late_orders"].sum())

top3 = by_state.sort_values("late_orders", ascending=False).head(3)
# print(top3.round({"late_pct": 2}).to_string(index=False))
# print(f"Результат: \n {result.value_counts()}")
# print(f"Опоздали {late_orders} из {eligible_orders} заказов ({late_pct:.2f}%)")
# print("Исключено из-за дат:", len(delivered) - eligible_orders)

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

print(by_month.round({"late_pct": 2}).to_string(index=False))