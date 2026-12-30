{{ config(materialized='incremental', unique_key='order_id') }}
-- One row per order: the newest version wins, whatever order the files arrive in.
with new_rows as (
  select raw->>'order_id' as order_id, raw->>'customer_key' as customer_key,
         (raw->>'ordered_at')::timestamp as ordered_at, (raw->>'updated_at')::timestamp as updated_at,
         raw->>'status' as status, raw->>'channel' as channel, raw->'lines' as lines,
         (raw->>'subtotal_cents')::bigint as subtotal_cents, (raw->>'shipping_cents')::bigint as shipping_cents,
         (raw->>'tax_cents')::bigint as tax_cents, _batch
  from {{ source('bronze', 'orders') }}
  {% if is_incremental() %} where _batch > (select max(_batch) from {{ this }}) {% endif %}
),
candidates as (
  select * from new_rows
  {% if is_incremental() %}
  union all by name
  select * from {{ this }} where order_id in (select order_id from new_rows)
  {% endif %}
)
select * from candidates
qualify row_number() over (partition by order_id order by updated_at desc, _batch desc) = 1
