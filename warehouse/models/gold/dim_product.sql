-- Slowly changing dimension, type 2: one row per version of a product, with its valid period.
with v as (
  select raw->>'sku' as sku, raw->>'name' as product_name, raw->>'category' as category,
         (raw->>'price_cents')::bigint as price_cents, (raw->>'cost_cents')::bigint as cost_cents,
         (raw->>'effective_from')::date as valid_from
  from {{ source('bronze', 'products') }}
  qualify row_number() over (partition by raw->>'sku', raw->>'effective_from' order by _batch desc) = 1
)
select sku || '@' || valid_from as product_key, *,
       coalesce(lead(valid_from) over (partition by sku order by valid_from), date '9999-12-31') as valid_to
from v
