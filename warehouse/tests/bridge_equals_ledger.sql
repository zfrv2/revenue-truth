-- Fails if the bridge does not land exactly on ledger net revenue, for any month.
with b as (select month, sum(cents) as cents from {{ ref('mart_revenue_bridge') }} group by 1),
l as (
  select month, sum(cents) as cents from (
    select strftime(date_key, '%Y-%m') as month, revenue_cents as cents from {{ ref('fct_order_line') }} where not is_cancelled
    union all select strftime(date_key, '%Y-%m'), -amount_cents from {{ ref('fct_refund') }}) group by 1)
select * from b full join l using (month) where b.cents is distinct from l.cents
