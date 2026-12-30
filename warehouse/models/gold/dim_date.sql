select d::date as date_key, strftime(d, '%Y-%m') as month, isodow(d) as weekday
from generate_series(date '2026-01-01', date '2027-12-31', interval 1 day) t(d)
