import duckdb
import pandas as pd

orders = pd.read_csv("data/raw/olist_orders_dataset.csv")

print(f"Строк в файле: {len(orders):,}")
print(f"Уникальных заказов: {orders['order_id'].nunique():,}")

duckdb.sql("""
    SELECT
        COUNT(*) AS total_orders,
        COUNT(*) FILTER (WHERE order_status = 'delivered') AS delivered_orders
    FROM orders
""").show()