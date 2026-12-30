import asyncio
import json

import duckdb
import pytest
from mcp import Client
from revenue_truth.agent import Assistant
from revenue_truth.gateway import Bedrock, Gateway, ModelError, Offline
from revenue_truth.mcp_server import build


class Fake(Offline):
    """A model that plans correctly and then answers with whatever the test says."""

    def __init__(self, answer=None, broken=()):
        self.answer, self.broken, self.used = answer, broken, []

    def call(self, model, task, payload):
        self.used.append(model["name"])
        if model["name"] in self.broken:
            raise ModelError("down")
        out, a, b = super().call(model, task, payload)
        return ({"text": self.answer} if self.answer and task == "answer" else out), a, b


def bot(store, tmp_path, provider=None):
    return Assistant(store["warehouse"], Gateway(provider, log=tmp_path / "usage.jsonl", wait=0), tmp_path / "incidents.log")


def test_a_number_the_model_invents_never_reaches_the_user(store, tmp_path):
    r = bot(store, tmp_path, Fake("Net revenue was EUR 9,999,999.00.")).ask("What was net revenue in October?")
    assert "9,999,999" not in r["answer"] and r["outcome"] == "answered"


def test_a_source_the_model_invents_never_reaches_the_user(store, tmp_path):
    r = bot(store, tmp_path, Fake("Keep it forever. [policy#made-up]")).ask("How long do we keep raw files?")
    assert "made-up" not in r["answer"] and "13 months" in r["answer"]


def test_margin_needs_the_finance_role(store, tmp_path):
    b, q = bot(store, tmp_path), "What is the gross margin by category?"
    assert b.ask(q)["outcome"] == "refused" and b.ask(q, "finance")["outcome"] == "answered"


def test_the_assistant_cannot_write_to_the_warehouse(store, tmp_path):
    with pytest.raises(duckdb.Error):
        bot(store, tmp_path).con.execute("delete from silver.slv_orders")


def test_nothing_is_recorded_until_a_person_approves(store, tmp_path):
    b, log = bot(store, tmp_path), tmp_path / "incidents.log"
    r = b.ask("Open an incident: the October load failed")
    assert r["outcome"] == "needs_approval" and not log.exists()
    assert b.approve(r["trace_id"], False)["outcome"] == "rejected" and not log.exists()
    r = b.ask("Open an incident: the October load failed")
    assert b.approve(r["trace_id"], True)["outcome"] == "recorded" and log.exists()
    with pytest.raises(KeyError):
        b.approve(r["trace_id"], True)  # one approval cannot be used twice


def test_when_the_large_model_is_down_the_small_one_answers(store, tmp_path):
    r = bot(store, tmp_path, Fake(broken=("Claude Sonnet 5.5",))).ask("What was net revenue in October?")
    assert [c["model"] for c in r["calls"]] == ["haiku", "haiku"] and r["outcome"] == "answered"


def test_when_every_model_is_down_the_user_gets_a_clear_message(store, tmp_path):
    r = bot(store, tmp_path, Fake(broken=("Claude Sonnet 5.5", "Claude Haiku 5.5"))).ask("What was net revenue?")
    assert r["outcome"] == "error" and "dashboard" in r["answer"]


def test_a_question_cannot_spend_more_than_its_budget(store, tmp_path, monkeypatch):
    monkeypatch.setattr(Fake, "call", lambda self, m, t, p: (Offline.call(self, m, t, p)[0], 1_000_000, 0))
    r = bot(store, tmp_path, Fake()).ask("What was net revenue in October?")
    assert len(r["calls"]) == 1 and r["outcome"] == "answered"  # planned, then answered without a second model call


def test_the_usage_log_holds_cost_but_not_the_question(store, tmp_path):
    bot(store, tmp_path).ask("What was net revenue in October?")
    rows = [json.loads(x) for x in (tmp_path / "usage.jsonl").read_text().splitlines()]
    assert [r["task"] for r in rows] == ["plan", "answer"] and all(r["usd"] > 0 for r in rows)
    assert "October" not in (tmp_path / "usage.jsonl").read_text()


def test_bedrock_request_and_reply_format(monkeypatch):
    """Checks our side of the Bedrock contract with a fake client. No call is made to AWS."""
    monkeypatch.setenv("BEDROCK_SMALL_MODEL", "model-from-env")
    seen = {}

    class Client:
        def converse(self, **a):
            seen.update(a)
            return {"output": {"message": {"content": [{"toolUse": {"input": {"intent": "document"}}}]}},
                    "usage": {"inputTokens": 900, "outputTokens": 40}}

    trace = {}
    assert Gateway(Bedrock(Client())).ask("plan", {"question": "x"}, trace) == {"intent": "document"}
    assert seen["modelId"] == "model-from-env" and seen["toolConfig"]["toolChoice"] == {"tool": {"name": "plan"}}
    assert trace["usd"] == pytest.approx((900 * .11 + 40 * .55) / 1e6)


def test_mcp_tools_apply_the_same_rules(store):
    async def go(role):
        async with Client(build(store["warehouse"], role)) as c:
            names = {t.name for t in (await c.list_tools()).tools}
            r = await c.call_tool("query_metric", {"metric": "gross_margin", "group_by": "category"})
            return names, json.loads(r.content[0].text)
    names, denied = asyncio.run(go("analyst"))
    assert names == {"query_metric", "list_metrics", "search_documents"} and "refused" in denied
    assert len(asyncio.run(go("finance"))[1]["rows"]) == 5


def test_api(store, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(store["dir"]))
    from fastapi.testclient import TestClient
    from revenue_truth.api import app
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    r = c.post("/ask", json={"question": "Open an incident: load failed"}).json()
    assert c.post(f"/approvals/{r['trace_id']}", json={"approve": False}).json()["outcome"] == "rejected"
    assert c.post("/approvals/none", json={"approve": True}).status_code == 404
    assert c.post("/ask", json={"question": "Show orders"}, headers={"x-role": "admin"}).status_code == 422
