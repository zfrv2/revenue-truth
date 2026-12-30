{{ config(materialized='incremental', unique_key='event_id') }}
-- One row per event_id. This removes network resends. A reloaded thank-you page is a new
-- event_id with the same transaction_id, so it stays here and is measured in the revenue bridge.
select raw->>'event_id' as event_id, raw->>'event_name' as event_name, raw->>'session_id' as session_id,
       (raw->>'event_at')::timestamp as event_at, raw->>'transaction_id' as transaction_id,
       (raw->>'value_cents')::bigint as value_cents, _batch
from {{ source('bronze', 'events') }}
{% if is_incremental() %} where _batch > (select max(_batch) from {{ this }}) {% endif %}
qualify row_number() over (partition by raw->>'event_id' order by _batch) = 1
