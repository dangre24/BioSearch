import os
from pathlib import Path
import subprocess
import sys

import pytest
from streamlit.testing.v1 import AppTest

from services import settings

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("flag", ["RENDER", "BIOSEARCH_DEMO"])
def test_host_cannot_open_personal_database(flag):
    env = dict(os.environ, DATABASE_URL="invalid://private")
    env.pop("RENDER", None)
    env.pop("RENDER_SERVICE_ID", None)
    env["BIOSEARCH_DEMO"] = "0"
    env[flag] = "1"
    subprocess.run(
        [sys.executable, "-B", "-c", """
from unittest.mock import patch
with patch("dotenv.load_dotenv") as load:
    from database.connection import DATABASE_URL
    load.assert_not_called()
assert DATABASE_URL == "sqlite:///:memory:"
"""],
        env=env, cwd=ROOT, check=True,
    )


def test_demo_navigation(monkeypatch):
    import demo
    from database import connection, operations

    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(operations, "SessionLocal", connection.VisitorSessions())
    monkeypatch.setattr(connection, "init_db", lambda: pytest.fail("DB init"))

    class Response:
        def json(self):
            return {"resultList": {"result": [
                {"pmid": "123", "source": "MED", "title": "Test paper", "pubYear": "2024",
                 "journalInfo": {"journal": {"title": "Example"}}}
            ]}}

    monkeypatch.setattr(demo, "request", lambda *args, **kwargs: Response())

    def visit():
        return AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()

    def navigate(app, name):
        app.sidebar.radio[0].set_value(name).run()
        assert not app.exception

    app = visit()
    assert not app.exception
    assert len(app.sidebar.radio[0].options) == 8
    app.text_input[0].set_value("BRCA1")
    app.button[0].click().run()
    assert not app.exception and not app.error
    navigate(app, "Analytics")
    assert app.metric[0].value == "1"
    navigate(app, "Database")
    navigate(app, "Search History")
    assert app.metric[0].value == "1"
    navigate(app, "Saved Topics")
    app.text_input[0].set_value("My topic")
    app.text_area[0].set_value("BRCA1")
    app.button[0].click().run()
    next(b for b in app.button if b.label == "Run Search").click().run()
    navigate(app, "Collection Monitor")
    assert app.metric[0].value == "1"
    assert not app.selectbox
    other = visit()
    assert other.metric[0].value == "0"
    navigate(other, "Saved Topics")
    assert not any(b.label == "Run Search" for b in other.button)
    navigate(app, "Research Search")
    assert app.metric[0].value == "1"
    navigate(app, "Protein Explorer")
    navigate(app, "Custom Sequence Analysis")
    app.button[0].click().run()
    assert not app.exception
    assert app.metric[0].value == "18 aa"
