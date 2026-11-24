# import duckdb
import pandas as pd

orders = pd.read_csv("data/raw/olist_orders_dataset.csv")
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

late_orders = is_late.sum()
eligible_orders = len(eligible)
late_pct = late_orders / eligible_orders * 100

print(f"Опоздали {late_orders} из {eligible_orders} заказов ({late_pct:.2f}%)")
print("Исключено из-за дат:", len(delivered) - eligible_orders)