"""Run the batch: ingest, then dbt build. All of it happens on a copy of the warehouse. The copy replaces
the live file only when every test has passed (write, audit, publish), so readers never see a failed load."""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import duckdb

from . import ROOT
from .ingest import ingest


def run(warehouse: Path, landing: Path, until: str | None = None, full_refresh: bool = False) -> dict:
    warehouse.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    work = warehouse.with_suffix(".building.duckdb")
    work.unlink(missing_ok=True)
    if warehouse.exists():
        shutil.copyfile(warehouse, work)
    with duckdb.connect(str(work)) as con:
        stats = ingest(con, landing, until)
    t1 = time.perf_counter()
    cmd = [str(Path(sys.executable).parent / "dbt"), "build", "--quiet", "--project-dir", str(ROOT / "warehouse"),
           "--profiles-dir", str(ROOT / "warehouse")] + (["--full-refresh"] if full_refresh else [])
    env = os.environ | {"WAREHOUSE": str(work), "DBT_TARGET_DIR": str(warehouse.parent / "dbt_target"),
                        "DBT_LOG_PATH": str(warehouse.parent / "dbt_logs")}
    out = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if out.returncode:
        raise RuntimeError(f"dbt build failed, so nothing was published. Look inside {work.name}.\n"
                           f"{out.stdout[-3000:]}{out.stderr[-2000:]}")
    os.replace(work, warehouse)
    return stats | dict(ingest_s=round(t1 - t0, 2), dbt_s=round(time.perf_counter() - t1, 2))
