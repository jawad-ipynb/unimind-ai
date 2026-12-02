
import os
import requests
import streamlit as st


# =========================================================
# CONFIG
# =========================================================

st.set_page_config(
    page_title="UniMind AI",
    page_icon="🧠",
    layout="wide"
)

API_URL = os.getenv(
    "UNIMIND_API_URL",
    "http://127.0.0.1:8000"
).rstrip("/")


# =========================================================
# SESSION STATE
# =========================================================

if "chat_id" not in st.session_state:
    st.session_state.chat_id = None

if "chat_data" not in st.session_state:
    st.session_state.chat_data = None


# =========================================================
# CSS
# =========================================================

st.markdown("""
<style>
.stApp {
    background:
        radial-gradient(circle at 15% 10%,
        rgba(40,80,180,.18), transparent 35%),
        radial-gradient(circle at 85% 20%,
        rgba(120,50,200,.14), transparent 30%),
        #080d1a;
    color: #f1f5ff;
}

.block-container {
    max-width: 1400px;
    padding-top: 2rem;
}

[data-testid="stSidebar"] {
    min-width: 290px !important;
    max-width: 290px !important;
    background: #0c1424;
    border-right: 1px solid rgba(130,150,210,.18);
}

[data-testid="stSidebar"] > div:first-child {
    padding: 1.2rem 1rem;
}

.brand {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 8px 4px 22px;
    border-bottom: 1px solid rgba(130,150,210,.16);
    margin-bottom: 18px;
}

.brand-icon {
    width: 44px;
    height: 44px;
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: 14px;
    font-size: 24px;
    background: linear-gradient(135deg,#2563eb,#7c3aed,#06b6d4);
}

.brand-title {
    font-size: 20px;
    font-weight: 800;
    color: white;
}

.brand-subtitle {
    font-size: 10px;
    letter-spacing: 1px;
    color: #8195b8;
    margin-top: 3px;
}

.section-label {
    color: #7d91b5;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.4px;
    margin: 18px 4px 8px;
    text-transform: uppercase;
}

.hero {
    padding: 28px 32px;
    border-radius: 22px;
    background: linear-gradient(
        120deg,
        rgba(30,64,175,.24),
        rgba(88,28,135,.18),
        rgba(8,145,178,.10)
    );
    border: 1px solid rgba(120,150,220,.2);
    margin-bottom: 22px;
}

.hero-title {
    color: white;
    font-size: 38px;
    line-height: 1.2;
    font-weight: 850;
    letter-spacing: -1px;
}

.gradient-text {
    background: linear-gradient(90deg,#60a5fa,#a78bfa,#22d3ee);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}

.hero-description {
    color: #a9b9d5;
    font-size: 15px;
    line-height: 1.7;
    margin-top: 12px;
}

.panel {
    background: rgba(17,27,47,.85);
    border: 1px solid rgba(125,150,220,.16);
    border-radius: 17px;
    padding: 20px;
    margin-bottom: 15px;
}

.panel-title {
    color: #f1f5ff;
    font-size: 17px;
    font-weight: 750;
    margin-bottom: 8px;
}

.panel-text {
    color: #91a2c1;
    font-size: 13px;
    line-height: 1.6;
}

.stButton button {
    border-radius: 11px;
    min-height: 40px;
    font-weight: 650;
}

[data-testid="stSidebar"] .stButton button {
    width: 100%;
    text-align: left;
    background: transparent;
    border: 1px solid transparent;
    color: #aab9d4;
}

[data-testid="stSidebar"] .stButton button:hover {
    background: rgba(65,105,225,.15);
    border-color: rgba(96,165,250,.2);
    color: white;
}

.stButton button[kind="primary"] {
    background: linear-gradient(90deg,#2563eb,#7c3aed);
    color: white;
    border: none;
}

[data-testid="stChatMessage"] {
    background: rgba(16,25,44,.7);
    border: 1px solid rgba(125,150,220,.12);
    border-radius: 15px;
    padding: 14px;
    margin-bottom: 12px;
}

.stChatInput textarea {
    background: #111b2e !important;
    color: white !important;
    border-radius: 13px !important;
}

.stFileUploader {
    background: rgba(17,27,47,.65);
    border: 1px solid rgba(125,150,220,.16);
    border-radius: 14px;
    padding: 12px;
}

.footer {
    text-align: center;
    color: #627493;
    font-size: 12px;
    padding: 25px 0 5px;
}
</style>
""", unsafe_allow_html=True)


# =========================================================
# API HELPERS
# =========================================================

def api_get(path):
    response = requests.get(
        f"{API_URL}{path}",
        timeout=30
    )
    response.raise_for_status()
    return response.json()


def api_post(path, data=None, files=None):
    response = requests.post(
        f"{API_URL}{path}",
        json=data,
        files=files,
        timeout=300
    )
    response.raise_for_status()
    return response.json()


def api_delete(path):
    response = requests.delete(
        f"{API_URL}{path}",
        timeout=30
    )
    response.raise_for_status()
    return response.json()


def load_recent_chats():
    try:
        return api_get("/chats")
    except Exception:
        return []


def create_new_chat():
    result = api_post(
        "/chats",
        data={"title": "New Chat"}
    )

    st.session_state.chat_id = result["id"]
    st.session_state.chat_data = None


def open_chat(chat_id):
    st.session_state.chat_id = chat_id

    st.session_state.chat_data = api_get(
        f"/chats/{chat_id}"
    )


def display_sources(sources):
    if not sources:
        return

    with st.expander("📚 Sources"):
        for index, source in enumerate(sources, start=1):

            filename = source.get(
                "filename",
                f"Source {index}"
            )

            page = source.get("page", "?")

            st.markdown(
                f"**{index}. {filename} — Page {page}**"
            )

            text = source.get("text", "")

            if text:
                st.caption(text)


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:

    st.markdown("""
    <div class="brand">
        <div class="brand-icon">🧠</div>
        <div>
            <div class="brand-title">UniMind AI</div>
            <div class="brand-subtitle">KNOWLEDGE WORKSPACE</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    if st.button(
        "＋  New Chat",
        type="primary",
        use_container_width=True
    ):
        create_new_chat()
        st.rerun()

    st.markdown(
        '<div class="section-label">Recent Chats</div>',
        unsafe_allow_html=True
    )

    recent_chats = load_recent_chats()

    if recent_chats:

        for chat in recent_chats:

            title = chat.get("title") or "New Chat"

            if len(title) > 34:
                title = title[:34] + "..."

            if st.button(
                f"💬  {title}",
                key=f"recent_{chat['id']}",
                use_container_width=True
            ):
                open_chat(chat["id"])
                st.rerun()

    else:
        st.caption("Your conversations will appear here.")

    st.markdown(
        '<div class="section-label">Workspace</div>',
        unsafe_allow_html=True
    )

    st.caption("Chats and documents are saved locally.")

    if st.session_state.chat_id:

        if st.button(
            "🗑️  Delete current chat",
            use_container_width=True
        ):
            try:
                api_delete(
                    f"/chats/{st.session_state.chat_id}"
                )

                st.session_state.chat_id = None
                st.session_state.chat_data = None

                st.rerun()

            except Exception as error:
                st.error(str(error))


# =========================================================
# MAIN AREA
# =========================================================

st.markdown("""
<div class="hero">
    <div class="hero-title">
        Your University’s Knowledge.<br>
        <span class="gradient-text">
            One Intelligent Workspace.
        </span>
    </div>

    <div class="hero-description">
        Upload your academic PDFs once. Ask questions, continue
        conversations, and return to your recent chats anytime.
    </div>
</div>
""", unsafe_allow_html=True)


# =========================================================
# CREATE FIRST CHAT AUTOMATICALLY
# =========================================================

if not st.session_state.chat_id:

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("""
        <div class="panel">
            <div class="panel-title">📚 Chat with your PDFs</div>
            <div class="panel-text">
                Upload lecture notes, assignments, or research papers.
                Ask questions and get answers from your documents.
            </div>
        </div>
        """, unsafe_allow_html=True)

    with col2:
        st.markdown("""
        <div class="panel">
            <div class="panel-title">💬 Persistent conversations</div>
            <div class="panel-text">
                Your chat history is saved. Close the app and come
                back later to continue where you stopped.
            </div>
        </div>
        """, unsafe_allow_html=True)

    if st.button(
        "Start your first chat →",
        type="primary"
    ):
        create_new_chat()
        st.rerun()

    st.stop()


# =========================================================
# LOAD SELECTED CHAT
# =========================================================

try:
    chat_data = api_get(
        f"/chats/{st.session_state.chat_id}"
    )

    st.session_state.chat_data = chat_data

except Exception as error:
    st.error(
        "Could not load this chat. "
        "Make sure the backend is running."
    )
    st.caption(str(error))
    st.stop()


chat = chat_data["chat"]
messages = chat_data["messages"]
documents = chat_data["documents"]

st.markdown(
    f"### 💬 {chat.get('title', 'New Chat')}"
)

# =========================================================
# DOCUMENT UPLOAD
# =========================================================

with st.expander(
    "📎 Add PDFs to this chat",
    expanded=len(documents) == 0
):

    uploaded_files = st.file_uploader(
        "Upload PDF documents",
        type=["pdf"],
        accept_multiple_files=True,
        key=f"upload_{st.session_state.chat_id}"
    )

    if uploaded_files:

        if st.button(
            "Upload and process PDFs",
            type="primary",
            key=f"process_{st.session_state.chat_id}"
        ):

            try:
                files = [
                    (
                        "files",
                        (
                            file.name,
                            file.getvalue(),
                            "application/pdf"
                        )
                    )
                    for file in uploaded_files
                ]

                with st.spinner(
                    "Reading PDFs and creating searchable knowledge..."
                ):
                    result = api_post(
                        f"/chats/{st.session_state.chat_id}/documents",
                        files=files
                    )

                st.success("PDFs processed successfully!")
                st.json(result)
                st.rerun()

            except Exception as error:
                st.error(f"Upload failed: {error}")


if documents:

    st.caption(
        "Documents attached to this conversation: "
        + ", ".join([
            document["filename"]
            for document in documents
        ])
    )

else:
    st.info(
        "Upload a PDF above to begin asking questions "
        "about your study material."
    )


# =========================================================
# DISPLAY CHAT HISTORY
# =========================================================

for message in messages:

    role = message["role"]

    if role not in ["user", "assistant"]:
        continue

    with st.chat_message(role):

        st.markdown(message["content"])

        sources = message.get("sources", [])

        if isinstance(sources, str):
            try:
                import json
                sources = json.loads(sources)
            except Exception:
                sources = []

        display_sources(sources)


# =========================================================
# SEND MESSAGE
# =========================================================

prompt = st.chat_input(
    "Ask a question about your documents..."
)

if prompt:

    try:

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):

            with st.spinner(
                "Searching your documents and conversation..."
            ):

                result = api_post(
                    f"/chats/{st.session_state.chat_id}/messages",
                    data={
                        "question": prompt,
                        "top_k": 5
                    }
                )

                answer = result.get(
                    "answer",
                    "I couldn't generate an answer."
                )

                sources = result.get("sources", [])

                st.markdown(answer)
                display_sources(sources)

        # Reload chat so the new messages and title appear.
        st.session_state.chat_data = api_get(
            f"/chats/{st.session_state.chat_id}"
        )

        st.rerun()

    except Exception as error:
        st.error(f"Could not send message: {error}")


st.markdown(
    '<div class="footer">UniMind AI · Your knowledge, remembered.</div>',
    unsafe_allow_html=True
)
