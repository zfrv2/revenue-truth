"""HTTP API. In the target design the gateway in front checks the sign-in token and passes the role on.
This local version reads the role from a header, so it must not be exposed to a network."""
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from . import ROOT
from .agent import Assistant
from .gateway import Bedrock, Gateway

DATA = Path(os.environ.get("DATA_DIR", ROOT / "data"))
app = FastAPI(title="Revenue Truth assistant")
bot = Assistant(DATA / "warehouse.duckdb", Gateway(Bedrock() if os.environ.get("PROVIDER") == "bedrock" else None,
                                                   log=DATA / "usage.jsonl"))
Role = Literal["analyst", "finance"]


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class Decision(BaseModel):
    approve: bool


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/ask")
def ask(body: Question, x_role: Role = Header("analyst")) -> dict:
    return bot.ask(body.question, x_role)


@app.post("/approvals/{trace_id}")
def approve(trace_id: str, body: Decision) -> dict:
    try:
        return bot.approve(trace_id, body.approve)
    except KeyError as e:
        raise HTTPException(404, str(e)) from e
