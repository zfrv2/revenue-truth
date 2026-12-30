"""Landing files -> bronze tables. Safe to run again: a file already loaded is skipped by its hash."""
import hashlib
import hmac
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow as pa
from pydantic import ValidationError

from .contracts import CONTRACTS

DDL = """
create schema if not exists bronze;
create schema if not exists ops;
create table if not exists ops.loaded_files (sha256 varchar primary key, path varchar, kind varchar,
    rows_ok integer, rows_rejected integer, loaded_at timestamp);
create table if not exists ops.quarantine (kind varchar, path varchar, row_no integer, reason varchar, raw varchar);
"""


def _pseudonym(email: str) -> str:
    """Keyed hash, so nobody can rebuild it by hashing a list of known emails without the key."""
    key = os.environ.get("PII_KEY", "local-demo-key").encode()
    return hmac.new(key, email.strip().lower().encode(), hashlib.sha256).hexdigest()[:16]


def _clean(kind: str, raw: str) -> str:
    row = json.loads(raw)
    CONTRACTS[kind].model_validate(row)
    if kind == "orders":
        row["customer_key"] = _pseudonym(row.pop("customer_email"))
    return json.dumps(row)


def _redact(kind: str, raw: str) -> str:
    """Quarantined rows are kept for repair, but without the email address."""
    try:
        row = json.loads(raw)
        if "customer_email" in row:
            row["customer_email"] = "[removed]"
        return json.dumps(row)
    except json.JSONDecodeError:
        return "[unreadable row]"


def ingest(con: duckdb.DuckDBPyConnection, landing: Path, until: str | None = None) -> dict:
    con.execute(DDL)
    for kind in CONTRACTS:
        con.execute(f"create table if not exists bronze.{kind} (raw json, _path varchar, _batch date)")
    done = {r[0] for r in con.execute("select sha256 from ops.loaded_files").fetchall()}
    stats = dict(files=0, skipped=0, ok=0, rejected=0)
    for path in sorted(landing.glob("*/*.ndjson")):
        batch = path.parent.name
        if until and batch > until:
            continue
        body = path.read_bytes()
        digest = hashlib.sha256(body).hexdigest()
        if digest in done:
            stats["skipped"] += 1
            continue
        kind, rel = path.stem.split("_")[0], str(path.relative_to(landing))
        good, bad = [], []
        for n, raw in enumerate(body.decode().splitlines(), 1):
            try:
                good.append(_clean(kind, raw))
            except (ValidationError, json.JSONDecodeError) as e:
                reason = "; ".join(f"{'.'.join(map(str, x['loc'])) or 'row'}: {x['msg']}" for x in e.errors()) \
                    if isinstance(e, ValidationError) else "not valid JSON"
                bad.append((kind, rel, n, reason, _redact(kind, raw)))
        con.begin()  # the rows and the "file loaded" mark succeed together or not at all
        try:
            if good:
                batch_table = pa.table({"raw": good})  # noqa: F841 (DuckDB reads it by name)
                con.execute(f"insert into bronze.{kind} select raw::json, ?, ?::date from batch_table", [rel, batch])
            if bad:
                con.executemany("insert into ops.quarantine values (?,?,?,?,?)", bad)
            con.execute("insert into ops.loaded_files values (?,?,?,?,?,?)",
                        [digest, rel, kind, len(good), len(bad), datetime.now(timezone.utc).replace(tzinfo=None)])
            con.commit()
        except Exception:
            con.rollback()
            raise
        done.add(digest)
        stats["files"] += 1
        stats["ok"] += len(good)
        stats["rejected"] += len(bad)
    return stats
