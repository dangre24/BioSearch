"""Create and browse reusable PubMed queries."""

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from database import operations
from services import collection, settings

LIMIT = 25 if settings.DEMO_MODE else 100
QUERY_LENGTH = 500 if settings.DEMO_MODE else None


def render_topics():
    st.header("Saved Topics")
    if notice := st.session_state.pop("topic_notice", None):
        st.success(notice)
    st.caption("Save a PubMed query for later. Saving does not run a search.")

    with st.form("new_topic"):
        name = st.text_input("Topic name", max_chars=100, placeholder="Breast cancer genetics")
        query = st.text_area("PubMed query", max_chars=QUERY_LENGTH, placeholder="BRCA1 AND breast cancer")
        limit = st.number_input("Maximum publications", min_value=1, max_value=LIMIT, value=20)
        submitted = st.form_submit_button("Save Topic", type="primary")

    if submitted:
        try:
            operations.save_topic(name, query, limit)
        except ValueError as error:
            st.warning(str(error))
        except SQLAlchemyError:
            st.error("Could not save the topic. Check the database connection.")
        else:
            st.success("Topic saved.")

    try:
        topics = operations.get_topics()
    except SQLAlchemyError:
        st.error("Could not load saved topics. Check the database connection.")
        return

    st.subheader(f"Your topics ({len(topics)})")
    if not topics:
        st.info("Use the form above to save your first topic.")
    for topic in topics:
        with st.container(border=True):
            st.text(topic["name"])
            st.code(topic["query"], language=None)
            st.caption(f'Limit {topic["max_results"]} · Saved {topic["created_at"]:%Y-%m-%d %H:%M} UTC')

            if st.button("Run Search", key=f'run_topic_{topic["id"]}'):
                with st.spinner("Searching PubMed…"):
                    run_topic(topic)
            manage_topic(topic)


def run_topic(topic):
    try:
        status, message = collection.collect(topic)
    except SQLAlchemyError:
        st.error("Could not access the collection log.")
        return
    display = {"Success": st.success, "Empty": st.info,
               "Failed": st.error, "Partial": st.warning}
    display[status](message)
    if status in ("Success", "Partial"):
        st.caption("Open Search History to read the linked papers.")


def manage_topic(topic):
    topic_id = topic["id"]
    with st.expander("Manage topic"):
        with st.form(f"edit_{topic_id}"):
            name = st.text_input("Name", topic["name"], max_chars=100)
            query = st.text_area("Query", topic["query"], max_chars=QUERY_LENGTH)
            limit = st.number_input("Result limit", 1, LIMIT, topic["max_results"])
            save = st.form_submit_button("Save changes")

        with st.form(f"delete_{topic_id}", clear_on_submit=True):
            st.caption("Deleting a topic keeps all publications and search history.")
            confirm = st.text_input("Type the saved topic name to confirm deletion")
            delete = st.form_submit_button("Delete topic")

        if not (save or delete):
            return
        try:
            if save:
                operations.update_topic(topic_id, name, query, limit)
                message = "Topic updated."
            elif confirm == topic["name"]:
                operations.delete_topic(topic_id)
                message = "Topic deleted."
            else:
                st.warning("Enter the exact saved name to delete this topic.")
                return
        except ValueError as error:
            st.warning(str(error))
        except SQLAlchemyError:
            st.error("Could not change this topic. Check the database connection.")
        else:
            st.session_state["topic_notice"] = message
            st.rerun()
