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
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr("database.connection.init_db", lambda: pytest.fail("DB init"))
    monkeypatch.setattr("database.operations.get_all_publications",
                        lambda: pytest.fail("Private data read"))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()
    assert not app.exception
    assert app.sidebar.radio[0].options == ["Custom Sequence Analysis", "Analytics"]
    app.button[0].click().run()
    assert not app.exception
    assert app.metric[0].value == "18 aa"
    app.sidebar.radio[0].set_value("Analytics").run()
    assert not app.exception
    assert app.metric[0].value == "6"
    assert app.metric[1].value == "3"
