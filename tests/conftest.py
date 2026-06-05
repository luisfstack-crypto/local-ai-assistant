import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from app.database import initialize_database, get_db_connection
from app.llm.tool_router import FunctionalToolRouter


@pytest.fixture(autouse=True)
def setup_db():
    initialize_database()
    yield
    with get_db_connection() as conn:
        conn.execute("DELETE FROM procedures")
        conn.execute("DELETE FROM activity_logs")
        conn.commit()


@pytest.fixture
def router():
    return FunctionalToolRouter()
