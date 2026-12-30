-- Walks from what web analytics reports to what the order ledger says, by month and cause.
-- Every order and every event falls into exactly one step, so the steps must add up to the cent.
with web as (
  select w.*, o.order_id, o.subtotal_cents, strftime(coalesce(o.ordered_at::date, w.date_key), '%Y-%m') as month
  from {{ ref('fct_web_purchase') }} w left join {{ ref('slv_orders') }} o on o.order_id = w.transaction_id
),
orders as (
  select strftime(ordered_at, '%Y-%m') as month, *,
         order_id in (select transaction_id from {{ ref('fct_web_purchase') }}) as tracked
  from {{ ref('slv_orders') }}
),
steps as (
  select month, 1 as step_no, 'Web analytics revenue' as step, sum(value_cents) as cents from web group by 1
  union all select month, 2, 'Same order reported twice', -sum(value_cents) from web where repeat_no > 1 group by 1
  union all select month, 3, 'Test purchases, no real order', -sum(value_cents) from web where repeat_no = 1 and order_id is null group by 1
  union all select month, 4, 'Tax and shipping counted as revenue', -sum(value_cents - subtotal_cents) from web where repeat_no = 1 and order_id is not null group by 1
  union all select month, 5, 'Orders never tracked (no consent)', sum(subtotal_cents) from orders where not tracked group by 1
  union all select month, 6, 'Cancelled orders', -sum(subtotal_cents) from orders where status = 'cancelled' group by 1
  union all select strftime(date_key, '%Y-%m'), 7, 'Refunds', -sum(amount_cents) from {{ ref('fct_refund') }} group by 1
)
select month, step_no, step, cents::bigint as cents from steps
