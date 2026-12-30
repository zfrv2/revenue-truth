"""Draws the diagrams as plain SVG. Run: python docs/diagrams/draw.py"""
from html import escape
from pathlib import Path

INK, HI = "currentColor", "#ffe600"


class Pic:
    def __init__(self, w, h, label):
        self.w, self.h, self.label, self.out = w, h, label, []

    def text(self, x, y, s, size=13, weight=400, anchor="middle", color=INK, dim=False):
        self.out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{color}"{" opacity=\".72\"" if dim else ""}>{escape(s)}</text>')

    def box(self, x, y, w, h, title, *lines, hi=False, round_=2, dash=False):
        fill = HI if hi else "none"
        self.out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{round_}" fill="{fill}" stroke="{INK}" stroke-width="1.5"{" stroke-dasharray=\"6 5\"" if dash else ""}/>')
        c = "#000" if hi else INK
        top = y + h / 2 - (len(lines) * 16) / 2 + 5
        self.text(x + w / 2, top, title, 14, 600, color=c)
        for i, s in enumerate(lines, 1):
            self.text(x + w / 2, top + 16 * i, s, 12, color=c, dim=not hi)

    def person(self, x, y, name):
        self.out.append(f'<circle cx="{x}" cy="{y}" r="11" fill="none" stroke="{INK}" stroke-width="1.5"/><path d="M{x-20} {y+38} a20 22 0 0 1 40 0 z" fill="none" stroke="{INK}" stroke-width="1.5"/>')
        self.text(x, y + 56, name, 13, 600)

    def zone(self, x, y, w, h, name):
        self.out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{INK}" stroke-dasharray="3 5" opacity=".6"/>')
        self.text(x + 10, y + 19, name, 12, 600, "start", dim=True)

    def arrow(self, pts, label="", at=None, anchor="middle", dash=False):
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        self.out.append(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="1.5"{" stroke-dasharray=\"5 4\"" if dash else ""}/>')
        (x1, y1), (x2, y2) = pts[-2], pts[-1]
        n = max(((x2 - x1) ** 2 + (y2 - y1) ** 2) ** .5, 1)
        ux, uy = (x2 - x1) / n, (y2 - y1) / n
        a, b = (x2 - 9 * ux - 4.5 * uy, y2 - 9 * uy + 4.5 * ux), (x2 - 9 * ux + 4.5 * uy, y2 - 9 * uy - 4.5 * ux)
        self.out.append(f'<polygon points="{x2},{y2} {a[0]:.1f},{a[1]:.1f} {b[0]:.1f},{b[1]:.1f}" fill="{INK}"/>')
        if label:
            lx, ly = at or ((x1 + x2) / 2, (y1 + y2) / 2 - 7)
            self.text(lx, ly, label, 12, anchor=anchor)

    def svg(self, standalone=False):
        ground = '<rect width="100%" height="100%" fill="#fff"/>' if standalone else ""
        extra = ' xmlns="http://www.w3.org/2000/svg" color="#111"' if standalone else ""
        return (f'<svg{extra} viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(self.label)}" '
                f'font-family="Hanken Grotesk, Arial, sans-serif">{ground}{"".join(self.out)}</svg>')


def context():
    p = Pic(900, 400, "Three people use Revenue Truth, which reads the shop system and web analytics and uses a language model")
    p.person(150, 40, "Finance analyst"); p.person(450, 40, "Marketing analyst"); p.person(750, 40, "Data engineer")
    p.box(320, 170, 260, 80, "Revenue Truth", "one revenue number, explained", hi=True)
    p.arrow([(150, 108), (150, 200), (320, 200)], "closes the month", (235, 192))
    p.arrow([(450, 108), (450, 170)], "asks questions", (458, 142), "start")
    p.arrow([(750, 108), (750, 200), (580, 200)], "fixes rejected rows", (665, 192))
    p.box(60, 310, 230, 62, "Shop system", "orders, refunds, products"); p.box(335, 310, 230, 62, "Web analytics", "events from consenting visitors")
    p.box(610, 310, 230, 62, "Language model", "Amazon Bedrock")
    p.arrow([(175, 310), (175, 278), (380, 278), (380, 250)], "daily files", (275, 271))
    p.arrow([(450, 310), (450, 250)], "daily files", (458, 296), "start")
    p.arrow([(520, 250), (520, 278), (725, 278), (725, 310)], "question and approved facts", (625, 271))
    return p


def containers():
    p = Pic(1120, 610, "AWS containers: files land in S3, an event starts Step Functions, dbt builds the lake, Athena serves the dashboard and the assistant, and the assistant calls Bedrock through a gateway")
    p.zone(150, 12, 800, 586, "AWS account, eu-central-1")
    p.box(12, 70, 116, 62, "Sources", "daily files")
    p.box(180, 70, 170, 62, "Landing bucket", "S3, versioned"); p.box(410, 70, 150, 62, "EventBridge", "file _SUCCESS")
    p.box(620, 70, 300, 62, "Daily load", "Step Functions, two steps")
    p.arrow([(128, 101), (180, 101)])
    p.arrow([(350, 101), (410, 101)], "event", (380, 92)); p.arrow([(560, 101), (620, 101)], "starts", (590, 92))
    p.box(620, 190, 140, 66, "1. Ingest", "contracts, hash"); p.box(780, 190, 140, 66, "2. Build", "dbt and tests")
    p.arrow([(690, 132), (690, 190)]); p.arrow([(850, 132), (850, 190)])
    p.box(180, 190, 170, 66, "Quarantine", "rejected rows, reasons")
    p.arrow([(620, 223), (350, 223)], "rows that break a contract", (485, 214))
    p.box(410, 320, 510, 66, "Lake on S3, Iceberg tables", "bronze, silver, gold; Glue catalog; KMS encryption")
    p.arrow([(690, 256), (690, 320)], "accepted rows", (682, 293), "end"); p.arrow([(850, 256), (850, 320)], "publishes", (842, 293), "end")
    p.box(180, 320, 170, 66, "Alerts", "SNS, alarms, budget")
    p.arrow([(780, 245), (770, 245), (770, 276), (265, 276), (265, 320)], "failure", (300, 269), dash=True)
    p.box(410, 440, 170, 66, "Athena", "scan limit per query")
    p.arrow([(495, 386), (495, 440)], "gold only", (503, 418), "start")
    p.box(650, 430, 270, 86, "Assistant", "Lambda, LangGraph, gateway", "own role, read-only on data", hi=True)
    p.arrow([(650, 473), (580, 473)], "metric", (615, 465))
    p.box(180, 440, 170, 66, "Approvals", "DynamoDB")
    p.arrow([(700, 516), (700, 560), (265, 560), (265, 506)], "waits for a person", (480, 553))
    p.box(970, 320, 138, 66, "Bedrock", "models, guardrail"); p.arrow([(920, 450), (1039, 450), (1039, 386)], "plan, answer", (1000, 442))
    p.box(970, 520, 138, 62, "People", "sign-in, dashboard"); p.arrow([(970, 551), (870, 551), (870, 516)], "question", (920, 543))
    return p


def schema():
    p = Pic(980, 405, "Star schema: order lines and refunds are facts, joined to date, product versions and customers")

    def table(x, y, name, fields, hi=False, w=250):
        h = 34 + 20 * len(fields)
        p.out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{INK}" stroke-width="1.5"/>'
                     f'<rect x="{x}" y="{y}" width="{w}" height="26" fill="{HI if hi else "none"}" stroke="{INK}" stroke-width="1.5"/>')
        p.text(x + 10, y + 18, name, 14, 600, "start", "#000" if hi else INK)
        for i, f in enumerate(fields):
            p.text(x + 10, y + 46 + 20 * i, f, 12, anchor="start")
        return h
    table(365, 20, "fct_order_line", ["one row per product per order", "order_line_key  (key)", "order_id", "product_key", "customer_key", "date_key", "qty, revenue_cents, cost_cents"], True)
    table(20, 20, "dim_product", ["product_key  (key: sku and date)", "sku, product_name, category", "price_cents, cost_cents", "valid_from, valid_to  (type 2)"])
    table(710, 20, "dim_date", ["date_key  (key)", "month, weekday"])
    table(710, 150, "dim_customer", ["customer_key  (key: keyed code)", "first_order_date, orders", "no email, no name"])
    table(20, 280, "fct_web_purchase", ["one row per purchase event", "transaction_id, value_cents", "repeat_no  (2 = sent again)"])
    table(365, 280, "mart_revenue_bridge", ["one row per month and cause", "month, step_no, step, cents"], True)
    table(710, 280, "fct_refund", ["one row per refund", "refund_id  (key), order_id", "date_key  (day of the order)"])
    p.arrow([(270, 70), (365, 70)], "1 to many", (317, 62)); p.arrow([(710, 50), (615, 50)], "1 to many", (662, 42)); p.arrow([(710, 180), (615, 180)], "1 to many", (662, 172))
    p.arrow([(270, 310), (365, 310)]); p.arrow([(710, 310), (615, 310)]); p.arrow([(490, 194), (490, 280)], "ledger revenue", (498, 242), "start")
    p.text(490, 395, "Tested on every load: bridge total equals ledger total, difference 0.00", 13, 600)
    return p


def sequence():
    p = Pic(1000, 560, "Sequence of one question: check, plan with the small model, permission and query, answer with the large model, verify")
    xs = dict(zip(["Person", "Assistant", "Gateway", "Metric layer", "Warehouse"], [80, 290, 510, 720, 920]))
    for n, x in xs.items():
        p.box(x - 68, 12, 136, 36, n, hi=n == "Assistant")
        p.out.append(f'<line x1="{x}" y1="48" x2="{x}" y2="548" stroke="{INK}" stroke-dasharray="2 5" opacity=".6"/>')

    def msg(y, a, b, s, back=False):
        p.arrow([(xs[a], y), (xs[b], y)], s, ((xs[a] + xs[b]) / 2, y - 7), dash=back)

    def note(y, who, s):
        x = xs[who]
        p.arrow([(x, y), (x + 34, y), (x + 34, y + 18), (x, y + 18)]); p.text(x + 42, y + 13, s, 12, anchor="start")
    msg(84, "Person", "Assistant", "gross margin by category?"); note(104, "Assistant", "check for blocked requests")
    msg(156, "Assistant", "Gateway", "plan (small model)"); msg(190, "Gateway", "Assistant", "metric, split, month", True)
    msg(228, "Assistant", "Metric layer", "gross_margin, category, role"); note(246, "Metric layer", "role allowed? split allowed?")
    msg(300, "Metric layer", "Warehouse", "one fixed query"); msg(334, "Warehouse", "Metric layer", "rows", True); msg(364, "Metric layer", "Assistant", "rows, or a refusal with the reason", True)
    msg(402, "Assistant", "Gateway", "answer (large model)"); msg(436, "Gateway", "Assistant", "text", True)
    note(456, "Assistant", "every number in the text must be in the rows"); msg(516, "Assistant", "Person", "answer", True)
    return p


def approval():
    p = Pic(980, 330, "BPMN: the assistant drafts an incident, a person approves or rejects, and only then is it recorded")
    for y, n in ((12, "Employee"), (116, "Assistant"), (220, "Engineer on call")):
        p.out.append(f'<rect x="12" y="{y}" width="956" height="104" fill="none" stroke="{INK}" opacity=".6"/>'); p.text(22, y + 20, n, 12, 600, "start", dim=True)
    circ = lambda x, y, w: p.out.append(f'<circle cx="{x}" cy="{y}" r="14" fill="none" stroke="{INK}" stroke-width="{w}"/>')
    circ(150, 64, 1.5); p.box(200, 38, 170, 52, "Report a problem"); p.arrow([(164, 64), (200, 64)])
    p.box(200, 142, 170, 52, "Draft incident"); p.arrow([(285, 90), (285, 142)])
    p.box(420, 142, 150, 52, "Stop and wait", hi=True); p.arrow([(370, 168), (420, 168)])
    p.box(420, 246, 150, 52, "Review draft"); p.arrow([(495, 194), (495, 246)])
    p.out.append(f'<path d="M640 246 l26 26 l-26 26 l-26 -26 z" fill="none" stroke="{INK}" stroke-width="1.5"/>'); p.text(640, 277, "X", 14, 600)
    p.arrow([(570, 272), (614, 272)])
    p.box(700, 142, 150, 52, "Record incident"); p.arrow([(640, 246), (640, 168), (700, 168)], "approved", (632, 208), "end")
    circ(910, 168, 3.5); p.arrow([(850, 168), (896, 168)]); circ(910, 272, 3.5); p.arrow([(666, 272), (896, 272)], "rejected: nothing is recorded", (780, 264))
    return p


ALL = dict(context=context, containers=containers, schema=schema, sequence=sequence, approval=approval)
if __name__ == "__main__":
    for name, f in ALL.items():
        (Path(__file__).parent / f"{name}.svg").write_text(f().svg(standalone=True))
