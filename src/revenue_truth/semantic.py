"""Turns {metric, group_by, month} into one safe, read-only query. Access is checked here, in code,
because a rule written only in a prompt can be talked around."""
import re

import duckdb
import yaml

from . import ROOT

METRICS = yaml.safe_load((ROOT / "src/revenue_truth/metrics.yml").read_text())["metrics"]
COLUMN = {"month": "strftime(date_key, '%Y-%m')", "channel": "channel", "category": "category", "step": "step"}


class NotAllowed(Exception):
    """The request is understood, and the answer is no. The message is safe to show."""


def query_metric(con: duckdb.DuckDBPyConnection, role: str, metric: str,
                 group_by: str | None = None, month: str | None = None) -> dict:
    m = METRICS.get(metric)
    if not m:
        raise NotAllowed(f"There is no approved metric called '{metric}'. Approved: {', '.join(METRICS)}.")
    if "roles" in m and role not in m["roles"]:
        raise NotAllowed(f"{m['label']} is limited to the {', '.join(m['roles'])} role.")
    group_by = m.get("always_by") or group_by
    if group_by and group_by not in m["by"]:
        raise NotAllowed(m.get("why_not", {}).get(group_by, f"{m['label']} cannot be split by {group_by}."))
    if month and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise NotAllowed("The month must look like 2026-10.")

    has_month_column = metric == "revenue_gap"
    where = "" if not month else f"where {'month' if has_month_column else COLUMN['month']} = ?"
    order = "min(step_no)" if group_by == "step" else "1"
    sql = (f"select {COLUMN[group_by]} as label, {m['sql']} as value from {m['from']} {where} group by 1 order by {order}"
           if group_by else f"select 'total' as label, {m['sql']} as value from {m['from']} {where}")
    rows = con.execute(sql, [month] if month else []).fetchall()
    rows = [dict(label=a, value=round(float(b), 2)) for a, b in rows if b is not None]
    if not rows:
        raise NotAllowed(f"There is no data for {month or 'this request'}.")
    return dict(metric=metric, label=m["label"], unit=m["unit"], group_by=group_by, month=month, rows=rows, sql=sql)
