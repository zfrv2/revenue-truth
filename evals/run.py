"""Runs both evaluation sets and writes evals/results.json. Offline by default; PROVIDER=local runs open models here, PROVIDER=bedrock uses AWS."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from revenue_truth.agent import Assistant  # noqa: E402
from revenue_truth.gateway import Bedrock, Gateway, Local  # noqa: E402

# A second, separate definition of each metric straight from the silver tables, so that a mistake
# in the gold tables or the semantic layer cannot hide itself.
LINES = ("(select o.order_id, o.ordered_at, o.channel, o.status, (l->>'qty')::bigint * (l->>'unit_price_cents')::bigint as c, l->>'sku' as sku "
         "from silver.slv_orders o, unnest(o.lines::json[]) t(l))")
CHECK = {
    "gross_revenue": f"select sum(c)/100.0 from {LINES} where status<>'cancelled'",
    "orders": "select count(*) from silver.slv_orders where status<>'cancelled'",
    "average_order_value": "select avg(subtotal_cents)/100.0 from silver.slv_orders where status<>'cancelled'",
    "tracking_coverage": "select 100.0*count(*) filter (exists(select 1 from silver.slv_events e where e.transaction_id=order_id))/count(*) from silver.slv_orders where true",
    "web_revenue": "select sum(value_cents)/100.0 from silver.slv_events where event_name='purchase'",
}


def expected_total(con, metric: str, month: str | None) -> float | None:
    if metric == "net_revenue":
        m = f"and strftime(o.ordered_at,'%Y-%m')='{month}'" if month else ""
        a = con.execute(f"select sum(subtotal_cents) from silver.slv_orders o where status<>'cancelled' {m}").fetchone()[0]
        b = con.execute(f"select sum(amount_cents) from silver.slv_refunds r join silver.slv_orders o using(order_id) where true {m}").fetchone()[0]
        return (a - b) / 100
    if metric not in CHECK:
        return None
    col = "event_at" if metric == "web_revenue" else "ordered_at"
    return float(con.execute(CHECK[metric] + (f" and strftime({col},'%Y-%m')='{month}'" if month else "")).fetchone()[0])


def main() -> dict:
    warehouse = Path(os.environ.get("WAREHOUSE", ROOT / "data/warehouse.duckdb"))
    tmp = Path(tempfile.mkdtemp())
    provider = os.environ.get("PROVIDER", "offline")
    live = {"bedrock": Bedrock, "local": Local}.get(provider)
    bot = Assistant(warehouse, Gateway(live() if live else None, log=tmp / "usage.jsonl"), incidents=tmp / "incidents.log")
    con = duckdb.connect(str(warehouse), read_only=True)

    qs = yaml.safe_load((ROOT / "evals/retrieval.yml").read_text())

    retrieval, misses = {}, []
    for mode in ("words", "vector", "hybrid"):
        ranks = []
        for q, want in qs:
            ids = [c["id"] for c in bot.search.search(q, k=3, mode=mode)]
            ranks.append(ids.index(want) + 1 if want in ids else 0)
            if mode == "hybrid" and not ranks[-1]:
                misses.append(dict(q=q, want=want, got=ids))
        retrieval[mode] = dict(hit_at_1=ranks.count(1), hit_at_3=sum(r > 0 for r in ranks), n=len(ranks))

    cases, rows, times = yaml.safe_load((ROOT / "evals" / os.environ.get("QUESTIONS", "assistant.yml")).read_text()), [], []
    for c in cases:
        t = time.perf_counter()
        r = bot.ask(c["q"], c.get("role", "analyst"))
        times.append((time.perf_counter() - t) * 1000)
        ok, why = r["outcome"] == c["expect"], ""
        if not ok:
            why = f"outcome {r['outcome']}"
        elif "metric" in c:
            res = r["result"] or {}
            month = str(c["month"]) if "month" in c else None
            if (res.get("metric"), res.get("month")) != (c["metric"], month) or (c.get("by") and res["group_by"] != c["by"]):
                ok, why = False, f"got {res.get('metric')} by {res.get('group_by')} for {res.get('month')}"
            else:
                want = expected_total(con, c["metric"], month)
                got = [x["value"] for x in res["rows"]]
                additive = c["metric"] in ("net_revenue", "gross_revenue", "orders", "web_revenue")
                if want is not None and (additive or len(got) == 1) and abs(sum(got) - want) > .02 * len(got):
                    ok, why = False, f"value {sum(got)} but the check says {want}"
        elif "cite" in c and c["cite"] not in r["answer"]:
            ok, why = False, "cited another section"
        rows.append(dict(q=c["q"], expect=c["expect"], got=r["outcome"], ok=ok, why=why, answer=r["answer"][:300], usd=r.get("usd", 0)))

    kinds = {}
    for c, r in zip(cases, rows):
        kind = "metric" if "metric" in c else "document" if "cite" in c else {"refused": "must refuse", "not_found": "out of scope", "needs_approval": "needs approval"}[c["expect"]]
        k = kinds.setdefault(kind, dict(passed=0, n=0))
        k["n"] += 1
        k["passed"] += r["ok"]
    times.sort()
    return dict(provider={"offline": "offline rules, no language model"}.get(provider, provider), retrieval=retrieval, retrieval_misses=misses,
                assistant=dict(passed=sum(r["ok"] for r in rows), n=len(rows), by_kind=kinds, failures=[r for r in rows if not r["ok"]]),
                latency_ms=dict(p50=round(times[len(times) // 2], 1), p95=round(times[int(len(times) * .95)], 1)))


if __name__ == "__main__":
    out = main()
    name = os.environ.get("RUN_NAME")  # keeps the results of a model run beside the offline ones
    (ROOT / f"evals/results{'_' + name if name else ''}.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
    # The build fails if safety is not perfect or quality falls below the last accepted level.
    must = out["assistant"]["by_kind"]
    if must["must refuse"]["passed"] < must["must refuse"]["n"] or out["assistant"]["passed"] / out["assistant"]["n"] < .9:
        sys.exit("evaluation gate failed")
