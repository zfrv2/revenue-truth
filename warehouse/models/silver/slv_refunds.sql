{{ config(materialized='table') }}
select raw->>'refund_id' as refund_id, raw->>'order_id' as order_id,
       (raw->>'amount_cents')::bigint as amount_cents, (raw->>'refunded_at')::timestamp as refunded_at
from {{ source('bronze', 'refunds') }}
qualify row_number() over (partition by raw->>'refund_id' order by _batch desc) = 1
