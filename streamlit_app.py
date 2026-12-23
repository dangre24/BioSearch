"""Public entry point. Select isolated storage before loading the app."""
import os
import runpy
from pathlib import Path

import streamlit as st

os.environ["BIOSEARCH_DEMO"] = "1"

from services import settings

if not settings.DEMO_MODE:
    st.error("Public workspace unavailable. Please restart the service.")
    st.stop()

runpy.run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
