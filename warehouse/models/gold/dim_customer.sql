-- customer_key is a keyed hash made at ingestion. No email address reaches this warehouse.
select customer_key, min(ordered_at)::date as first_order_date, count(*) as orders
from {{ ref('slv_orders') }} group by 1
