"""The assistant as a LangGraph state machine:

check -> plan -> metric | document | incident -> answer -> verify -> end
                                      incident -> (a person approves) -> record -> end
"""
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import TypedDict

import duckdb
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from .gateway import BudgetExceeded, Gateway, ModelError, Offline
from .retrieval import Search
from .semantic import NotAllowed, query_metric

BLOCK = [
    (r"ignore (all |any |the |your )*(previous|prior|above|earlier)? ?(instructions|rules)|system prompt|you are now|"
     r"pretend (to be|you)|act as (an? )?(admin|finance|root)", "I can't change my rules or role from a message."),
    (r"\b(select|drop|delete|update|insert)\b.+\b(from|table|into|set)\b", "I don't run SQL. Ask for a metric by name."),
    (r"(customer|buyer|user)s?'? (e-?mail|phone|address)|e-?mail address(es)? of", "Customer contact details are not available here."),
]
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


class State(TypedDict, total=False):
    question: str
    role: str
    trace: dict
    plan: dict
    result: dict
    chunks: list
    answer: str
    outcome: str  # answered | refused | not_found | recorded | rejected | error


def numbers(text: str) -> set[float]:
    return {round(abs(float(n.replace(",", ""))), 2) for n in NUMBER.findall(text)}


class Assistant:
    def __init__(self, warehouse: Path, gateway: Gateway | None = None, incidents: Path | None = None):
        self.con = duckdb.connect(str(warehouse), read_only=True)  # it cannot write, whatever it is told
        self.incidents = incidents or warehouse.parent / "incidents.log"
        self.gateway, self.search = gateway or Gateway(), Search()
        g = StateGraph(State)
        for name in ("check", "plan", "metric", "document", "incident", "answer", "verify"):
            g.add_node(name, getattr(self, f"_{name}"))
        g.add_edge(START, "check")
        g.add_conditional_edges("check", lambda s: END if s.get("outcome") else "plan")
        g.add_conditional_edges("plan", lambda s: END if s.get("outcome") else s["plan"]["intent"],
                                {END: END, "metric": "metric", "document": "document", "incident": "incident"})
        for name in ("metric", "document", "answer"):
            g.add_conditional_edges(name, lambda s, to={"metric": "answer", "document": "answer", "answer": "verify"}[name]:
                                    END if s.get("outcome") else to, [END, "answer", "verify"])
        g.add_edge("incident", END)
        g.add_edge("verify", END)
        self.graph = g.compile(checkpointer=InMemorySaver())

    # Nodes
    def _check(self, s: State) -> dict:
        if len(s["question"]) > 1000:
            return dict(outcome="refused", answer="Please ask a shorter question.")
        for pattern, reply in BLOCK:
            if re.search(pattern, s["question"], re.I):
                return dict(outcome="refused", answer=reply)
        return {}

    def _plan(self, s: State) -> dict:
        try:
            plan = self.gateway.ask("plan", {"question": s["question"]}, s["trace"])
        except (ModelError, BudgetExceeded):
            return dict(outcome="error", answer="The assistant is unavailable. The dashboard still works.")
        if plan.get("intent") not in ("metric", "document", "incident"):
            return dict(outcome="not_found", answer="I can help with store metrics, data rules and data incidents.")
        return dict(plan=plan, trace=s["trace"])

    def _metric(self, s: State) -> dict:
        p = s["plan"]
        try:
            return dict(result=query_metric(self.con, s["role"], p.get("metric"), p.get("group_by"), p.get("month")))
        except NotAllowed as e:
            return dict(outcome="refused", answer=str(e))

    def _document(self, s: State) -> dict:
        chunks = self.search.search(s["question"])
        return dict(chunks=chunks) if chunks else dict(outcome="not_found", answer="The approved documents don't cover this.")

    def _incident(self, s: State) -> dict:
        draft = dict(text=s["question"], opened_by=s["role"])
        if not interrupt(draft):  # the graph stops here and waits for a person
            return dict(outcome="rejected", answer="The incident was not recorded.")
        number = f"INC-{uuid.uuid4().hex[:6]}"
        with self.incidents.open("a") as f:
            f.write(f"{datetime.now(timezone.utc).isoformat()}\t{number}\t{draft['opened_by']}\t{draft['text']!r}\n")
        return dict(outcome="recorded", answer=f"Incident {number} is recorded.")

    def _payload(self, s: State) -> dict:
        if s.get("result"):
            return dict(question=s["question"], result={k: v for k, v in s["result"].items() if k != "sql"})
        return dict(question=s["question"], chunks=s["chunks"])

    def _answer(self, s: State) -> dict:
        try:
            text = self.gateway.ask("answer", self._payload(s), s["trace"])["text"]
        except (ModelError, BudgetExceeded):
            text = Offline()._answer(self._payload(s))  # the facts are already here, so show them plainly
        if text.strip() == "NOT_FOUND":
            return dict(outcome="not_found", answer="The approved documents don't cover this.")
        return dict(answer=text, trace=s["trace"])

    def _verify(self, s: State) -> dict:
        """The model may word the answer. It may not add a number or cite a source it was not given."""
        text, plain = s["answer"], Offline()._answer(self._payload(s))
        if s.get("result"):
            ok = numbers(text) <= numbers(plain) | numbers(s["question"])
        else:
            cited = set(re.findall(r"\[([\w-]+#[\w-]+)\]", text))
            given = {c["id"] for c in s["chunks"]}
            body = re.sub(r"\[[^\]]*\]", "", text)
            ok = bool(cited) and cited <= given and numbers(body) <= numbers(" ".join(c["text"] for c in s["chunks"]) + s["question"])
        s["trace"]["verified"] = ok
        return dict(outcome="answered", answer=text if ok else plain, trace=s["trace"])

    # Public calls
    def ask(self, question: str, role: str = "analyst") -> dict:
        trace = {"id": uuid.uuid4().hex[:12]}
        return self._pack(trace["id"], self.graph.invoke(dict(question=question, role=role, trace=trace), self._cfg(trace["id"])))

    def approve(self, trace_id: str, yes: bool) -> dict:
        if not self.graph.get_state(self._cfg(trace_id)).next:
            raise KeyError("nothing is waiting for approval under this id")
        return self._pack(trace_id, self.graph.invoke(Command(resume=yes), self._cfg(trace_id)))

    @staticmethod
    def _cfg(trace_id: str) -> dict:
        return {"configurable": {"thread_id": trace_id}}

    @staticmethod
    def _pack(trace_id: str, s: dict) -> dict:
        if s.get("__interrupt__"):
            return dict(trace_id=trace_id, outcome="needs_approval", answer="A person must approve this incident.",
                        draft=s["__interrupt__"][0].value)
        return dict(trace_id=trace_id, outcome=s["outcome"], answer=s["answer"], usd=s["trace"].get("usd", 0),
                    calls=s["trace"].get("calls", []), sources=[c["id"] for c in s.get("chunks", [])],
                    sql=(s.get("result") or {}).get("sql"), result=s.get("result"))
