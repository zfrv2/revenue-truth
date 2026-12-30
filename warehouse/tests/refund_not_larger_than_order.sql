select r.order_id from {{ ref('fct_refund') }} r join {{ ref('slv_orders') }} o using (order_id)
group by r.order_id, o.subtotal_cents having sum(r.amount_cents) > o.subtotal_cents
