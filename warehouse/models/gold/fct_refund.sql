-- Grain: one row per refund, dated by the ORDER, so that net revenue follows the sale it corrects.
select r.refund_id, r.order_id, o.ordered_at::date as date_key, o.channel, r.amount_cents
from {{ ref('slv_refunds') }} r join {{ ref('slv_orders') }} o using (order_id)
