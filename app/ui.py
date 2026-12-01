import requests
import streamlit as st

from app.config import get_settings

settings = get_settings()
API_URL = settings.api_url.rstrip("/")

st.set_page_config(page_title="UniMind AI", page_icon="🎓", layout="wide")
st.title("🎓 UniMind AI")
st.caption("University knowledge assistant — ask questions grounded in your uploaded PDFs.")

with st.sidebar:
    st.header("Knowledge base")
    uploaded_files = st.file_uploader("Upload university PDFs", type=["pdf"], accept_multiple_files=True)
    if st.button("Index documents", type="primary", disabled=not uploaded_files):
        try:
            files = [("files", (file.name, file.getvalue(), "application/pdf")) for file in uploaded_files]
            with st.spinner("Extracting and indexing documents..."):
                response = requests.post(f"{API_URL}/documents/ingest", files=files, timeout=300)
            response.raise_for_status()
            st.success(response.json().get("message", "Documents indexed"))
            st.json(response.json())
        except requests.RequestException as exc:
            st.error(f"API request failed: {exc}")

    top_k = st.slider("Number of retrieved passages", min_value=1, max_value=10, value=5)
    st.info("Answers are based on indexed documents. Verify important information against the original source.")

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("sources"):
            with st.expander("Sources"):
                for source in message["sources"]:
                    st.markdown(f"**[{source['id']}]** {source['source']} — page {source['page']}")
                    st.caption(source["text"])

question = st.chat_input("Ask about your university documents...")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        try:
            with st.spinner("Searching documents and generating an answer..."):
                response = requests.post(f"{API_URL}/query", json={"question": question, "top_k": top_k}, timeout=120)
            response.raise_for_status()
            result = response.json()
            st.markdown(result["answer"])
            if result.get("sources"):
                with st.expander("Sources"):
                    for source in result["sources"]:
                        st.markdown(f"**[{source['id']}]** {source['source']} — page {source['page']}")
                        st.caption(source["text"])
            st.session_state.messages.append({"role": "assistant", "content": result["answer"], "sources": result.get("sources", [])})
        except requests.RequestException as exc:
            st.error(f"Could not reach the API: {exc}. Start the backend with `uvicorn app.main:app --reload`.")
