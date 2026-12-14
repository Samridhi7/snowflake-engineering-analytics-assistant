"""Streamlit interface with an offline preview and a Snowflake MCP integration."""

import streamlit as st

from assistant_demo.demo import QUESTIONS, offline_answer
from assistant_demo.snowflake_client import answer_and_sources, ask_via_mcp, make_checklist

st.set_page_config(page_title="Pipeline Analytics Assistant")
st.title("Pipeline Analytics Assistant")
mode = st.radio("Data source", ["Offline preview", "Snowflake Cortex"], horizontal=True)
if mode == "Offline preview":
    st.caption("Local synthetic data and preset questions. Snowflake Cortex is available in live mode.")
    question = st.selectbox("Example question", QUESTIONS)
else:
    question = st.text_input("Ask about pipeline runs or runbooks", QUESTIONS[0], max_chars=1000)

if st.button("Ask", type="primary", disabled=not question.strip()):
    st.session_state.pop("answer", None)
    try:
        with st.spinner("Checking pipeline data and runbooks…"):
            if mode == "Offline preview":
                response = offline_answer(question)
            else:
                settings = st.secrets["snowflake"]
                response = ask_via_mcp(settings["account"], settings["pat"], question)
            st.session_state.answer = (mode, *answer_and_sources(response))
    except ValueError as exc:
        st.error(str(exc))
    except Exception as exc:
        st.error(f"Could not load an answer ({type(exc).__name__}). Check your Snowflake settings.")

saved = st.session_state.get("answer")
if saved and saved[0] == mode:
    _, answer, sources = saved
    st.markdown(answer)
    if sources:
        st.subheader("Runbook sources")
        for source in sources:
            with st.expander(source.get("doc_title") or source.get("doc_id") or "Runbook"):
                st.text(source.get("text") or "No excerpt returned.")
        excerpt = next((item["text"] for item in sources if item.get("text")), "")
        if mode == "Snowflake Cortex" and excerpt and st.button("Make a checklist from the first source"):
            try:
                with st.spinner("Formatting the cited excerpt…"):
                    checklist = make_checklist(st.secrets["snowflake"], excerpt)
                st.markdown(checklist or "The model returned an empty checklist.")
            except Exception as exc:
                st.error(f"Checklist unavailable ({type(exc).__name__}). Check the model and role privileges.")
