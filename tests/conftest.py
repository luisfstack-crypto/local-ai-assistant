import sys
import os
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

# The logger is initialized on import. Redirect it before importing app modules.
_test_logs = tempfile.TemporaryDirectory(prefix="local-ai-test-logs-")
os.environ["LOGS_DIR"] = _test_logs.name

from app import database
from app.llm.tool_router import FunctionalToolRouter


@pytest.fixture(autouse=True)
def setup_db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", str(tmp_path / "test.db"))
    database.initialize_database()


@pytest.fixture
def router():
    return FunctionalToolRouter()
