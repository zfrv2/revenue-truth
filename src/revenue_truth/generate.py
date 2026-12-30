"""Create the fictional store's source files, one folder per day, with known faults.

The faults are planted on purpose and counted in truth.json. The pipeline never
reads truth.json; only the tests do, to check that the pipeline found every fault.
All money is in integer cents.
"""
import json
import random
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path

START = date(2026, 9, 1)
DAYS = 90
TAX_FIX_DAY = date(2026, 10, 12)  # until then the web tag sent value incl. tax + shipping
CATEGORIES = {"Lighting": (2500, 18000), "Textiles": (1200, 9000), "Kitchen": (900, 14000),
              "Furniture": (9000, 90000), "Decor": (700, 6000)}
CHANNELS = ["organic", "paid_search", "email", "social", "direct"]


def generate(out: Path, orders_per_day: int = 400, seed: int = 7) -> dict:
    rnd = random.Random(seed)
    shutil.rmtree(out, ignore_errors=True)
    files: dict[tuple[str, date], list[dict]] = {}
    truth = dict(orders=0, rejected_orders=0, rejected_events=0, duplicate_events=0, resent_files=0,
                 ga4_raw=0, duplicates=0, unknown_ids=0, tax_shipping=0, untracked=0,
                 cancelled=0, refunds=0, net_revenue=0)
    last = START + timedelta(days=DAYS - 1)

    def put(kind: str, day: date, row: dict) -> None:
        files.setdefault((kind, min(day, last)), []).append(row)

    # Products: a full list on day one, then only changes (new price or new category).
    products = {}
    for n in range(200):
        cat = rnd.choice(list(CATEGORIES))
        price = rnd.randint(*CATEGORIES[cat])
        products[f"SKU-{n:04d}"] = dict(sku=f"SKU-{n:04d}", name=f"{cat} item {n}", category=cat,
                                        price_cents=price, cost_cents=int(price * rnd.uniform(.4, .7)),
                                        effective_from=START.isoformat())
    for p in products.values():
        put("products", START, dict(p))
    changes = {START + timedelta(days=d): rnd.sample(sorted(products), 6) for d in range(10, DAYS, 10)}

    seq = 0
    for d in range(DAYS):
        day = START + timedelta(days=d)
        for sku in changes.get(day, []):
            p = products[sku]
            p["price_cents"] = int(p["price_cents"] * rnd.choice([.9, 1.1, 1.2]))
            if rnd.random() < .4:
                p["category"] = rnd.choice(list(CATEGORIES))
            p["effective_from"] = day.isoformat()
            put("products", day, dict(p))

        for _ in range(int(orders_per_day * rnd.uniform(.8, 1.25))):
            seq += 1
            oid = f"ORD-{seq:07d}"
            ts = datetime(day.year, day.month, day.day) + timedelta(seconds=rnd.randrange(86400))
            lines = [dict(sku=s, qty=rnd.choice([1, 1, 1, 2, 3]), unit_price_cents=products[s]["price_cents"])
                     for s in rnd.sample(sorted(products), rnd.choice([1, 1, 2, 3]))]
            subtotal = sum(x["qty"] * x["unit_price_cents"] for x in lines)
            shipping = 0 if subtotal > 10000 else 590
            tax = round(subtotal * .20)
            order = dict(order_id=oid, customer_email=f"customer{rnd.randrange(9000)}@example.com",
                         ordered_at=ts.isoformat(), updated_at=ts.isoformat(), status="placed", currency="EUR",
                         channel=rnd.choice(CHANNELS), lines=lines, subtotal_cents=subtotal,
                         shipping_cents=shipping, tax_cents=tax)
            put("orders", day, order)
            truth["orders"] += 1

            # The same order comes again when its status changes (change data capture).
            is_cancelled = rnd.random() < .04
            done = ts + timedelta(days=rnd.randint(1, 4))
            put("orders", done.date(), order | dict(status="cancelled" if is_cancelled else "shipped",
                                                    updated_at=done.isoformat()))
            if is_cancelled:
                truth["cancelled"] += subtotal
            else:
                truth["net_revenue"] += subtotal
                if rnd.random() < .06:
                    amount = rnd.choice([subtotal, subtotal // 2])
                    back = ts + timedelta(days=rnd.randint(5, 20))
                    if back.date() <= last:
                        put("refunds", back.date(), dict(refund_id=f"REF-{seq:07d}", order_id=oid,
                                                         amount_cents=amount, refunded_at=back.isoformat()))
                        truth["refunds"] += amount
                        truth["net_revenue"] -= amount

            # Web analytics sees only visitors who gave consent.
            if rnd.random() < .13:
                truth["untracked"] += subtotal
                continue
            extra = tax + shipping if day < TAX_FIX_DAY else 0
            session = f"S-{seq:07d}"
            lands = day + timedelta(days=rnd.randint(1, 3) if rnd.random() < .03 else 0)  # late files
            for i, name in enumerate(["view_item", "add_to_cart", "purchase"]):
                put("events", lands, dict(event_id=f"E-{seq:07d}-{i}", event_name=name, session_id=session,
                                          event_at=(ts - timedelta(minutes=9 - 3 * i)).isoformat(),
                                          transaction_id=oid if name == "purchase" else None,
                                          value_cents=subtotal + extra if name == "purchase" else None))
            truth["ga4_raw"] += subtotal + extra
            truth["tax_shipping"] += extra
            if rnd.random() < .025:  # thank-you page reloaded: new event, same order
                put("events", lands, dict(event_id=f"E-{seq:07d}-R", event_name="purchase", session_id=session,
                                          event_at=(ts + timedelta(minutes=5)).isoformat(),
                                          transaction_id=oid, value_cents=subtotal + extra))
                truth["ga4_raw"] += subtotal + extra
                truth["duplicates"] += subtotal + extra

        for _ in range(int(orders_per_day * 1.5)):  # visits without a purchase
            seq += 1
            ts = datetime(day.year, day.month, day.day) + timedelta(seconds=rnd.randrange(86400))
            put("events", day, dict(event_id=f"E-{seq:07d}-0", event_name="view_item", session_id=f"S-{seq:07d}",
                                    event_at=ts.isoformat(), transaction_id=None, value_cents=None))
        for n in range(2):  # staging site sends test purchases to the live property
            value = rnd.randint(1000, 30000)
            put("events", day, dict(event_id=f"E-T{d:03d}{n}", event_name="purchase", session_id="S-TEST",
                                    event_at=f"{day}T03:00:00", transaction_id=f"TEST-{d}-{n}", value_cents=value))
            truth["ga4_raw"] += value
            truth["unknown_ids"] += value

        # Rows that break the contract. They must end in quarantine, never in a report.
        good = dict(order_id="", customer_email="x@example.com", ordered_at=f"{day}T12:00:00",
                    updated_at=f"{day}T12:00:00", status="placed", currency="EUR", channel="email",
                    lines=[dict(sku="SKU-0001", qty=1, unit_price_cents=1000)], subtotal_cents=1000,
                    shipping_cents=0, tax_cents=200)
        for n, fault in enumerate([dict(order_id=None), dict(subtotal_cents=99999), dict(currency="???"),
                                   dict(lines=[dict(sku="SKU-0001", qty=-1, unit_price_cents=1000)])]):
            put("orders", day, good | dict(order_id=f"BAD-{d:03d}-{n}") | fault)
            truth["rejected_orders"] += 1
        put("events", day, dict(event_id=f"E-BAD-{d}", event_name="purchase", session_id="S", event_at="yesterday",
                                transaction_id="x", value_cents=100))
        truth["rejected_events"] += 1

    for (kind, day), rows in files.items():
        if kind == "events":  # the network sends about 1% of events twice, same event_id
            again = [r for r in rows if not r["event_id"].startswith("E-BAD") and rnd.random() < .01]
            truth["duplicate_events"] += len(again)
            rows = rows + again
        folder = out / day.isoformat()
        folder.mkdir(parents=True, exist_ok=True)
        text = "".join(json.dumps(r) + "\n" for r in rows)
        (folder / f"{kind}.ndjson").write_text(text)
        if kind == "orders" and day.day == 15:  # the source system sends the same file twice
            (folder / "orders_resend.ndjson").write_text(text)
            truth["resent_files"] += 1
    (out / "truth.json").write_text(json.dumps(truth, indent=2))
    return truth
