"""One million real sales lines from a UK gift retailer, 2009 to 2011.

Data: Chen, D. (2012). Online Retail II. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D (CC BY 4.0).
Copy used here: the R package onlineretail2 by Allan Quadros, whose README limits use to non-commercial purposes.
The data is downloaded, not stored in this repository.
"""
import hashlib
import json
import time
import urllib.request
from pathlib import Path

import duckdb

URL = "https://raw.githubusercontent.com/allanvc/onlineretail2/35b2729b7bb4c46831cb4fb4efde29edd3a8dd7e/data/onlineretail2.rda"
SHA256 = "be2480b1fcb1fa123f90d731f63ab3cf44f6c97cba0a38eabee93759d411c6f7"
HERE = Path(__file__).parent
DATA = HERE.parent / "data" / "real"


def load(con) -> None:
    import pyreadr
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / "onlineretail2.rda"
    if not path.exists():
        urllib.request.urlretrieve(URL, path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise SystemExit("the downloaded file is not the expected one")
    frame = next(iter(pyreadr.read_r(str(path)).values()))
    frame["row_no"] = range(1, len(frame) + 1)
    # The file is two yearly extracts, one after the other. The second starts where the date jumps back.
    con.register("frame", frame)
    con.execute("""create or replace table raw as
        with j as (select *, lag(InvoiceDate) over (order by row_no) as before from frame)
        select row_no, 1 + (sum((InvoiceDate < before - interval 5 day)::int) over (order by row_no))::int as extract_no,
               Invoice as invoice, StockCode as stock_code, Description as description, Quantity as quantity,
               InvoiceDate as invoiced_at, Price as price, CustomerID as customer_id, Country as country from j""")


def layout(con) -> dict:
    """What storage layout does to the bytes a monthly report must read. Bytes are what Athena charges for."""
    csv, whole, parts = DATA / "sales.csv", DATA / "sales.parquet", DATA / "by_month"
    con.execute(f"copy classified to '{csv}' (header)")
    con.execute(f"copy classified to '{whole}' (format parquet, compression zstd)")
    con.execute(f"copy (select *, strftime(invoiced_at, '%Y-%m') as month from classified) to '{parts}' (format parquet, compression zstd, partition_by (month), overwrite_or_ignore)")
    month = next((parts / "month=2011-11").glob("*.parquet"))

    def columns(path: Path) -> int:
        return con.execute("select sum(total_compressed_size) from parquet_metadata(?) where path_in_schema in ('amount', 'row_class')",
                           [str(path)]).fetchone()[0]
    return dict(csv=csv.stat().st_size, parquet=whole.stat().st_size, parquet_two_columns=int(columns(whole)),
                parquet_two_columns_one_month=int(columns(month)))


def main() -> dict:
    t = time.perf_counter()
    con = duckdb.connect()
    load(con)
    t1 = time.perf_counter()
    con.execute((HERE / "model.sql").read_text())
    model_s = time.perf_counter() - t1

    def rows(sql):
        r = con.execute(sql)
        names = [d[0] for d in r.description]
        return [dict(zip(names, map(lambda v: float(v) if hasattr(v, "as_tuple") else v, x))) for x in r.fetchall()]

    out = dict(
        rows=rows("select count(*) as n from raw")[0]["n"],
        classes=rows("select row_class, count(*) as n, sum(amount) as gbp from classified group by 1 order by 2 desc"),
        bridge=rows("select * from bridge order by step_no"),
        net=rows("select sum(amount) as gbp from fct_sales")[0]["gbp"],
        # Three proofs that must hold
        checks=dict(
            unexplained_rows=rows("select count(*) as n from classified where row_class = 'unexplained'")[0]["n"],
            bridge_minus_ledger=round(rows("select (select sum(gbp) from bridge) - (select sum(amount) from fct_sales) as d")[0]["d"], 2),
            copies_not_in_second_extract=rows("""select count(*) as n from (
                select invoice, stock_code, description, quantity, invoiced_at, price, customer_id, country from classified where row_class = 'second copy'
                except all select invoice, stock_code, description, quantity, invoiced_at, price, customer_id, country from classified where extract_no = 2)""")[0]["n"]),
        monthly=rows("""select strftime(invoiced_at, '%Y-%m') as month, sum(amount) filter (amount > 0 and extract_no > 0) as naive,
                        sum(amount) filter (row_class in ('sale', 'cancellation')) as net from classified group by 1 order by 1"""),
        top_by_naive=rows("""with n as (select upper(stock_code) as sku, sum(amount) filter (amount > 0) as naive from classified group by 1),
                             t as (select sku, sum(amount) as net from fct_sales group by 1),
                             r as (select sku, naive, coalesce(net, 0) as net, rank() over (order by naive desc) as naive_rank,
                                          rank() over (order by coalesce(net, 0) desc) as net_rank from n left join t using (sku))
                             select r.*, product_name from r left join dim_product using (sku) order by naive_rank limit 10"""),
        no_customer=rows("""select 100.0 * count(*) filter (customer_id is null) / count(*) as pct_rows,
                            100.0 * sum(amount) filter (customer_id is null) / sum(amount) as pct_revenue from fct_sales""")[0],
        layout_bytes=layout(con), model_seconds=round(model_s, 2), total_seconds=round(time.perf_counter() - t, 1))
    (HERE / "results.json").write_text(json.dumps(out, indent=2))
    assert out["checks"] == dict(unexplained_rows=0, bridge_minus_ledger=0.0, copies_not_in_second_extract=0), out["checks"]
    return out


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
