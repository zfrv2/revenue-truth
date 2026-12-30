import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from revenue_truth.generate import generate  # noqa: E402
from revenue_truth.pipeline import run  # noqa: E402


@pytest.fixture(scope="session")
def store(tmp_path_factory):
    """A small store: about 60 orders a day for 90 days, loaded in one go."""
    d = tmp_path_factory.mktemp("store")
    truth = generate(d / "landing", orders_per_day=60, seed=3)
    stats = run(d / "warehouse.duckdb", d / "landing")
    return dict(dir=d, truth=truth, stats=stats, warehouse=d / "warehouse.duckdb", landing=d / "landing")
