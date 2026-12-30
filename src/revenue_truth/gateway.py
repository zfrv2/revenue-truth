"""The only door to a model. Routing, retry, fallback, budget and the usage log all live here,
so the agent never knows which model or vendor answered."""
import json
import os
import re
import time
from pathlib import Path

import yaml

from . import ROOT

CONFIG = yaml.safe_load((ROOT / "src/revenue_truth/models.yml").read_text())
PLAN_SCHEMA = {
    "type": "object", "required": ["intent"], "additionalProperties": False,
    "properties": {
        "intent": {"enum": ["metric", "document", "incident", "other"]},
        "metric": {"enum": [*yaml.safe_load((ROOT / "src/revenue_truth/metrics.yml").read_text())["metrics"], None]},
        "group_by": {"enum": ["month", "channel", "category", "step", None]},
        "month": {"type": ["string", "null"], "description": "YYYY-MM"},
    }}


class ModelError(Exception):
    pass


class BudgetExceeded(Exception):
    pass


class Offline:
    """Rules in place of a model, so the whole system runs and is tested with no account and no cost.
    It understands far less language than a real model. It is a test double, not a product feature."""
    METRICS = [("gross_margin", r"margin|profit"), ("tracking_coverage", r"coverage|share of orders.*track"),
               ("revenue_gap", r"\bgap\b|bridge|differ|disagree|mismatch"),
               ("web_revenue", r"(web|analytics|ga4).*(revenue|sales)"), ("average_order_value", r"average order|\baov\b"),
               ("gross_revenue", r"gross (revenue|sales)"), ("net_revenue", r"revenue|sales"),
               ("orders", r"(how many|number of|count of) orders|orders (by|in|per)")]
    MONTHS = {m: f"2026-{i:02d}" for i, m in enumerate(
        "january february march april may june july august september october november december".split(), 1)}

    def call(self, model: dict, task: str, payload: dict) -> tuple[dict, int, int]:
        out = self._plan(payload["question"]) if task == "plan" else {"text": self._answer(payload)}
        return out, len(json.dumps(payload)) // 4, len(json.dumps(out)) // 4  # about 4 characters per token

    def _plan(self, question: str) -> dict:
        q = question.lower()
        if re.search(r"\b(open|create|log|raise|file)\b.*\bincident", q) and not re.search(r"^(when|how|who|should)", q):
            return {"intent": "incident"}
        numeric = re.search(r"how much|how many|what (is|was|were) (the |our )?(total|net|gross|web|average|aov|margin|"
                            r"tracking|revenue|sales|number)|^show|^give|\bby (month|channel|category)|how big|"
                            r"\b(in|for) (" + "|".join(self.MONTHS) + ")", q)
        metric = next((m for m, p in self.METRICS if re.search(p, q)), None)
        if numeric and metric:
            by = re.search(r"\b(?:by|per) (month|channel|category)", q)
            month = next((v for k, v in self.MONTHS.items() if re.search(rf"\b{k}\b", q)), None)
            return {"intent": "metric", "metric": metric, "group_by": by[1] if by else None, "month": month}
        return {"intent": "document"}

    def _answer(self, p: dict) -> str:
        if "result" in p:
            r = p["result"]
            fmt = {"EUR": lambda v: f"EUR {v:,.2f}", "percent": lambda v: f"{v:.2f}%", "count": lambda v: f"{v:,.0f}"}[r["unit"]]
            when = f" for {r['month']}" if r["month"] else ""
            if len(r["rows"]) == 1:
                return f"{r['label']}{when}: {fmt(r['rows'][0]['value'])}."
            return f"{r['label']}{when} by {r['group_by']}: " + "; ".join(f"{x['label']}: {fmt(x['value'])}" for x in r["rows"]) + "."
        c = p["chunks"][0]
        return f"{c['text']} [{c['id']}]"


class Bedrock:
    """Amazon Bedrock Converse API. The plan is forced through a tool schema, so it is always valid JSON."""

    def __init__(self, client=None):
        if client is None:
            import boto3
            client = boto3.client("bedrock-runtime")
        self.client = client

    def call(self, model: dict, task: str, payload: dict) -> tuple[dict, int, int]:
        prompt = (ROOT / f"src/revenue_truth/prompts/{task}.md").read_text()
        args = dict(modelId=os.environ[model["id_env"]], system=[{"text": prompt}],
                    messages=[{"role": "user", "content": [{"text": json.dumps(payload)}]}],
                    inferenceConfig={"maxTokens": 700})
        if task == "plan":
            args["toolConfig"] = {"tools": [{"toolSpec": {"name": "plan", "description": "Record the plan.",
                                                          "inputSchema": {"json": PLAN_SCHEMA}}}],
                                  "toolChoice": {"tool": {"name": "plan"}}}
        try:
            r = self.client.converse(**args)
        except Exception as e:  # throttling, timeouts and outages all mean: try again or fall back
            raise ModelError(str(e)) from e
        parts, use = r["output"]["message"]["content"], r["usage"]
        out = next((x["toolUse"]["input"] for x in parts if "toolUse" in x), None) if task == "plan" \
            else {"text": "".join(x.get("text", "") for x in parts)}
        if not out:
            raise ModelError("the model returned no plan")
        return out, use["inputTokens"], use["outputTokens"]


class Local:
    """An open model on this machine through llama.cpp: no account, no cost, no data leaves the computer.
    The plan is forced into the schema by a grammar, so it is always valid JSON (it can still be wrong)."""

    def __init__(self, small: str | None = None, large: str | None = None):
        self.paths = {"plan": small or os.environ["LOCAL_SMALL_MODEL"], "answer": large or os.environ["LOCAL_LARGE_MODEL"]}
        self.loaded = {}

    def call(self, model: dict, task: str, payload: dict) -> tuple[dict, int, int]:
        path = self.paths[task]
        if path not in self.loaded:
            from llama_cpp import Llama
            self.loaded[path] = Llama(path, n_ctx=4096, n_threads=os.cpu_count(), seed=0, verbose=False)
        prompt = (ROOT / f"src/revenue_truth/prompts/{task}.md").read_text()
        more = {"response_format": {"type": "json_object", "schema": PLAN_SCHEMA}} if task == "plan" else {}
        r = self.loaded[path].create_chat_completion(
            messages=[{"role": "system", "content": prompt + "\n/no_think"}, {"role": "user", "content": json.dumps(payload)}],
            temperature=0, max_tokens=400, **more)
        text, use = r["choices"][0]["message"]["content"], r["usage"]
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
        try:
            out = json.loads(text) if task == "plan" else {"text": text}
        except json.JSONDecodeError as e:
            raise ModelError("the model returned no plan") from e
        return out, use["prompt_tokens"], use["completion_tokens"]


class Gateway:
    def __init__(self, provider=None, log: Path | None = None, retries: int = 1, wait: float = .2):
        self.provider, self.log, self.retries, self.wait = provider or Offline(), log, retries, wait

    def ask(self, task: str, payload: dict, trace: dict) -> dict:
        tier, last = CONFIG["tasks"][task], None
        if trace.get("usd", 0) >= CONFIG["budget_usd_per_question"]:
            raise BudgetExceeded("this question has used its budget")
        for name in CONFIG["tiers"][tier]["models"]:
            model = CONFIG["models"][name]
            for attempt in range(self.retries + 1):
                t = time.perf_counter()
                try:
                    out, tin, tout = self.provider.call(model, task, payload)
                except ModelError as e:
                    last = e
                    self._write(trace, task, name, attempt, t, error=str(e))
                    time.sleep(self.wait * 2 ** attempt)
                    continue
                usd = (tin * model["usd_in"] + tout * model["usd_out"]) / 1e6
                trace["usd"] = trace.get("usd", 0) + usd
                trace.setdefault("calls", []).append(dict(task=task, model=name, tokens_in=tin, tokens_out=tout, usd=usd))
                self._write(trace, task, name, attempt, t, tokens_in=tin, tokens_out=tout, usd=usd)
                return out
        raise ModelError(f"all models failed for task {task}: {last}")

    def _write(self, trace: dict, task: str, model: str, attempt: int, started: float, **more) -> None:
        if self.log:
            row = dict(trace_id=trace.get("id"), task=task, model=model, attempt=attempt,
                       ms=round((time.perf_counter() - started) * 1000, 1), **more)
            with self.log.open("a") as f:
                f.write(json.dumps(row) + "\n")  # no question text in the log: it can hold personal data
