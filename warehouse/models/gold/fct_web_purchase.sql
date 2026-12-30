-- Grain: one row per purchase event. repeat_no > 1 means the same order was reported again.
select event_id, transaction_id, event_at::date as date_key, value_cents,
       row_number() over (partition by transaction_id order by event_at, event_id) as repeat_no
from {{ ref('slv_events') }} where event_name = 'purchase'
