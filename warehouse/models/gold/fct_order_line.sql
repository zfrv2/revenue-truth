-- Grain: one row per product per order. Joined to the product version valid on the order date.
with lines as (
  select o.* exclude (lines), unnest(from_json(o.lines, '[{"sku":"VARCHAR","qty":"BIGINT","unit_price_cents":"BIGINT"}]')) as l
  from {{ ref('slv_orders') }} o
)
select x.order_id || '-' || x.l.sku as order_line_key, x.order_id, p.product_key, x.customer_key,
       x.ordered_at::date as date_key, x.channel, x.status = 'cancelled' as is_cancelled,
       x.l.qty as qty, x.l.qty * x.l.unit_price_cents as revenue_cents, x.l.qty * p.cost_cents as cost_cents
from lines x
left join {{ ref('dim_product') }} p
  on p.sku = x.l.sku and x.ordered_at::date >= p.valid_from and x.ordered_at::date < p.valid_to
