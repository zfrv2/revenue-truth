-- Input: table raw(row_no, extract_no, invoice, stock_code, description, quantity, invoiced_at, price, customer_id, country)
-- One pass, one rule: every row gets exactly one class, and no row is deleted.

create or replace table classified as
select *, round(quantity * price, 2)::decimal(14,2) as amount,
  case
    -- The two yearly extracts both contain 1 to 9 December 2010. Keep the second extract.
    when extract_no = 1 and invoiced_at >= (select min(invoiced_at) from raw where extract_no = 2) then 'second copy'
    when invoice ilike 'A%' or stock_code = 'B' then 'bad debt'
    when stock_code in ('POST', 'DOT', 'C2', 'C3') then 'postage'
    when stock_code in ('BANK CHARGES', 'AMAZONFEE', 'CRUK') then 'fees'
    when upper(stock_code) in ('M', 'D', 'S') or stock_code ilike 'ADJUST%' or stock_code ilike 'TEST%' then 'manual entry'
    when stock_code ilike 'gift%' then 'gift voucher'      -- money received, but nothing sold until it is used
    when price = 0 then 'stock correction'
    when invoice ilike 'C%' then 'cancellation'
    when quantity > 0 and price > 0 then 'sale'
    else 'unexplained'
  end as row_class
from raw;

create or replace table fct_sales as
select row_no, invoice, upper(stock_code) as sku, invoiced_at, customer_id::bigint as customer_id, country,
       quantity::bigint as quantity, amount, row_class
from classified where row_class in ('sale', 'cancellation');

-- Descriptions change over time and are sometimes notes ("damaged?"), so take the most used one from real sales.
create or replace table dim_product as
select upper(stock_code) as sku, arg_max(description, n) as product_name
from (select upper(stock_code) as stock_code, description, count(*) as n from classified where row_class = 'sale' group by 1, 2) group by 1;

create or replace table bridge as
select 1 as step_no, 'All positive lines in the file' as step, sum(amount) as gbp from classified where amount > 0
union all select 2, 'Same nine days in both extracts', -sum(amount) from classified where row_class = 'second copy' and amount > 0
union all select 3, 'Postage, fees and manual entries', -sum(amount) from classified where row_class in ('postage', 'fees', 'manual entry', 'bad debt', 'gift voucher') and amount > 0
union all select 4, 'Cancelled lines', sum(amount) from classified where row_class = 'cancellation';
