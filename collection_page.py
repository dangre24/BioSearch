"""Collection controls and monitoring for the local Streamlit app."""

import pandas as pd
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from services import collection, settings


def render_collection():
    st.header("Collection Monitor")
    st.caption("All saved topics · Times in UTC")
    try:
        if settings.DEMO_MODE:
            st.caption("Manual runs from Saved Topics appear here. Scheduling is local only.")
        else:
            _dashboard()
        _activity()
    except SQLAlchemyError:
        st.error("Could not access the collection database. Check your database connection.")


def _dashboard():
    options = {0: "Off", 1: "Hourly", 24: "Daily", 168: "Weekly"}
    hours, due, checked = collection.schedule()
    with st.form("schedule"):
        choice = st.selectbox("Collect all saved topics", list(options.values()),
                              index=list(options).index(hours))
        st.caption("Saving resets the next run to one interval from now. Off pauses future runs.")
        if st.form_submit_button("Save schedule"):
            collection.configure(next(k for k, v in options.items() if v == choice))
            hours, due, checked = collection.schedule()
            st.success("Schedule saved.")

    if hours:
        st.write(f"Next due: {due:%Y-%m-%d %H:%M} UTC")
        st.caption("Run this in a separate terminal from the project folder and leave it open.")
        st.code("python collect_topics.py --watch", language="bash")
        if not checked or (collection.utc_now() - checked).total_seconds() > 180:
            st.warning("No recent schedule check. Verify the worker is running.")
        st.caption("Scheduled searches use PubMed entry dates. The result limit may omit matches.")
    if checked:
        st.caption(f"Last schedule check: {checked:%Y-%m-%d %H:%M:%S} UTC")


def _activity():
    st.button("Refresh activity")
    rows = collection.recent_runs()
    st.subheader("Recent activity")
    st.caption("Last 100 saved-topic attempts, including manual and batch searches.")
    if not rows:
        st.info("Run a saved topic to see collection activity.")
        return

    data = pd.DataFrame(rows)
    a, b, c = st.columns(3)
    a.metric("Attempts", len(rows))
    b.metric("New papers", int(data.added.sum()))
    c.metric("Failed or partial", int(data.status.isin(["Failed", "Partial"]).sum()))
    statuses = st.multiselect("Filter by status", sorted(data.status.unique()))
    if statuses:
        data = data[data.status.isin(statuses)]
    st.dataframe(data[["started", "topic", "status", "mode", "retrieved", "added",
                       "skipped", "search_id", "detail", "finished", "query"]], hide_index=True)
