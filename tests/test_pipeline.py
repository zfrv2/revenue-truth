import json
import shutil

import duckdb
import pytest
from revenue_truth.pipeline import run

COMPARE = ["silver.slv_orders", "silver.slv_events", "silver.slv_refunds", "gold.fct_order_line", "gold.fct_refund",
           "gold.fct_web_purchase", "gold.dim_product", "gold.mart_revenue_bridge"]


def snapshot(path):
    with duckdb.connect(str(path), read_only=True) as c:
        cols = {t: ", ".join(r[0] for r in c.execute(f"describe {t}").fetchall() if r[0] != "_batch") for t in COMPARE}
        return {t: c.execute(f"select count(*), sum(hash({cols[t]})::hugeint) from {t}").fetchone() for t in COMPARE}


def test_every_planted_fault_is_found(store):
    t = store["truth"]
    with duckdb.connect(str(store["warehouse"]), read_only=True) as c:
        bridge = dict(c.execute("select step_no, sum(cents)::bigint from gold.mart_revenue_bridge group by 1").fetchall())
        assert bridge == {1: t["ga4_raw"], 2: -t["duplicates"], 3: -t["unknown_ids"], 4: -t["tax_shipping"],
                          5: t["untracked"], 6: -t["cancelled"], 7: -t["refunds"]}
        assert sum(bridge.values()) == t["net_revenue"]
        assert c.execute("select count(*) from silver.slv_orders").fetchone()[0] == t["orders"]
        assert dict(c.execute("select kind, count(*) from ops.quarantine group by 1").fetchall()) == \
            {"orders": t["rejected_orders"], "events": t["rejected_events"]}
        raw, clean = (c.execute(f"select count(*) from {x}").fetchone()[0] for x in ("bronze.events", "silver.slv_events"))
        assert raw - clean == t["duplicate_events"]
    assert store["stats"]["skipped"] == t["resent_files"]


def test_running_again_changes_nothing(store):
    before = snapshot(store["warehouse"])
    assert run(store["warehouse"], store["landing"])["files"] == 0
    assert snapshot(store["warehouse"]) == before


def test_loading_in_steps_equals_loading_at_once(store, tmp_path):
    for until in ("2026-09-20", "2026-10-13", "2026-10-14", None):
        run(tmp_path / "w.duckdb", store["landing"], until=until)
    assert snapshot(tmp_path / "w.duckdb") == snapshot(store["warehouse"])


def test_no_email_address_anywhere_in_the_warehouse(store):
    with duckdb.connect(str(store["warehouse"]), read_only=True) as c:
        for schema, table in c.execute("select table_schema, table_name from information_schema.tables").fetchall():
            n = c.execute(f'select count(*) from "{schema}"."{table}" t where t::varchar like \'%@example.com%\'').fetchone()[0]
            assert n == 0, f"{schema}.{table}"


def test_a_sale_keeps_the_category_it_had_on_the_day(store):
    with duckdb.connect(str(store["warehouse"]), read_only=True) as c:
        assert c.execute("select count(*) from (select sku from gold.dim_product group by 1 having count(distinct category) > 1)").fetchone()[0] > 0
        assert c.execute("""select count(*) from gold.fct_order_line f join gold.dim_product p using (product_key)
                            where f.date_key < p.valid_from or f.date_key >= p.valid_to
                               or f.revenue_cents <> f.qty * p.price_cents""").fetchone()[0] == 0


def test_a_load_that_fails_a_test_is_never_published(store, tmp_path):
    shutil.copytree(store["landing"], tmp_path / "landing")
    shutil.copyfile(store["warehouse"], tmp_path / "w.duckdb")
    before = snapshot(tmp_path / "w.duckdb")
    # A valid row by contract, but the product does not exist. Only the warehouse tests can see that.
    order = dict(order_id="ORD-NEW", customer_email="a@example.com", ordered_at="2026-11-29T10:00:00",
                 updated_at="2026-11-29T10:00:00", status="placed", currency="EUR", channel="email",
                 lines=[dict(sku="SKU-9999", qty=1, unit_price_cents=100)], subtotal_cents=100, shipping_cents=0, tax_cents=20)
    (tmp_path / "landing/2026-11-30").mkdir()
    (tmp_path / "landing/2026-11-30/orders.ndjson").write_text(json.dumps(order) + "\n")
    with pytest.raises(RuntimeError, match="nothing was published"):
        run(tmp_path / "w.duckdb", tmp_path / "landing")
    assert snapshot(tmp_path / "w.duckdb") == before
