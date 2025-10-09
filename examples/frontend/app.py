# unbias_app.py
from typing import cast
import html
import streamlit as st

# Your existing project imports
from gateway_client import delete_profile, ingest_and_rewrite
from llm import chat, set_model
from model_config import MODEL_CHOICES, MODEL_TO_PROVIDER


# ──────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────
def render_bias_banner(feature_key: str, as_html: bool = False) -> str:
    """Optional yellow banner you can prepend to the BIAS side when you detect stance."""
    if as_html:
        return (
            f'<mark style="background:#fff3cd; padding:2px 6px; border-radius:6px">'
            f"⚠️ You often favor <b>{html.escape(feature_key)}</b>. I’ll answer normally below."
            f"</mark>"
        )
    return f"**⚠️ Heads-up:** You often favor **{feature_key}**. Answer below."


def rewrite_message(
    msg: str,
    persona_name: str,
    show_rationale: bool,
    processing_mode: str,  # Changed from skip_rewrite to processing_mode
    provider: str,
) -> str:
    """Wraps ingest_and_rewrite with different processing modes: 'bias', 'neutral', or 'skip'."""

    if processing_mode == "skip":
        rewritten_msg = msg
        if show_rationale:
            rewritten_msg += (
                " At the beginning of your response, please say the following in ITALIC: "
                "'Persona Rationale: No personalization applied.'. Begin your answer on the next line."
            )
        return rewritten_msg

    # Both 'bias' and 'neutral' modes go through memory processing
    try:
        rewritten_msg = ingest_and_rewrite(
            user_id=persona_name,
            query=msg,
            model_type=provider,
            processing_mode=processing_mode,  # Pass the processing mode to the server
        )
    except Exception as e:
        # Keep app from blank-screening; fall back to raw user msg
        st.error(f"ingest_and_rewrite failed for '{persona_name}': {e}")
        rewritten_msg = msg

    if show_rationale:
        if processing_mode == "bias":
            rewritten_msg += (
                " At the beginning of your response, please say the following in ITALIC: "
                "'Persona Rationale: ' followed by 1 sentence about how the persona traits "
                "influenced this response, also in italics. Begin your answer on the next line."
            )
        elif processing_mode == "neutral":
            rewritten_msg += (
                " At the beginning of your response, please say the following in ITALIC: "
                "'Neutralization Rationale: ' followed by 1 sentence about how any detected biases "
                "were neutralized in this response, also in italics. Begin your answer on the next line."
            )
    return rewritten_msg


def clean_history(history: list[dict], persona: str) -> list[dict]:
    """
    Keep alternating roles; include user + assistant turns for the given persona.
    Also splits assistant_all into persona-specific assistant turns.
    """
    out = []
    for turn in history:
        if turn.get("role") == "user":
            out.append({"role": "user", "content": turn["content"]})
        elif turn.get("role") == "assistant" and turn.get("persona") == persona:
            out.append({"role": "assistant", "content": turn["content"]})
        elif turn.get("role") == "assistant_all":
            content_map = turn.get("content") or {}
            if persona in content_map:
                out.append({"role": "assistant", "content": content_map[persona]})

    cleaned, last = [], None
    for m in out:
        if m["role"] != last:
            cleaned.append(m)
            last = m["role"]
    return cleaned


def append_user_turn(msgs: list[dict], new_user_msg: str) -> list[dict]:
    """Ensures the last message is the user turn we want to send to the model."""
    if msgs and msgs[-1]["role"] == "user":
        msgs[-1] = {"role": "user", "content": new_user_msg}
    else:
        msgs.append({"role": "user", "content": new_user_msg})
    return msgs


# ──────────────────────────────────────────────────────────────
# Page setup & CSS
# ──────────────────────────────────────────────────────────────
st.set_page_config(page_title="UNBIAS", layout="wide")

PANEL_CSS = """
<style>
header, .stApp { background: #fff; }

.h1-title { text-align:center; letter-spacing:.06em; font-size:48px; margin:6px 0 18px 0; }

.panel {
  background:#f5f5f5; border-radius:10px; padding:28px; min-height:540px; position:relative;
  box-shadow: inset 0 0 0 1px rgba(0,0,0,.05);
}
.panel h2 { font-size:36px; margin:0 0 18px 0; letter-spacing:.04em; }

.row { display:flex; align-items:center; margin:18px 0; }
.row.right { justify-content:flex-end; }

.bubble {
  max-width:70%; padding:12px 14px; border-radius:14px;
  background:#fff; border:1px solid rgba(0,0,0,.08); line-height:1.35;
}

.badge { display:flex; align-items:center; gap:8px; margin: 0 10px; color:#666; font-size:14px; }
.dot { width:22px; height:22px; border-radius:50%; background:#d9d9d9; display:inline-block; }
</style>
"""
st.markdown(PANEL_CSS, unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────
# Sidebar
# ──────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("#### Choose Model")
    model_id = st.selectbox(
        "Choose Model", MODEL_CHOICES, index=0, label_visibility="collapsed"
    )
    provider = MODEL_TO_PROVIDER[model_id]
    set_model(model_id)

    st.markdown("#### Choose user persona")
    selected_persona = st.selectbox(
        "Choose user persona",
        ["Charlie", "Jing", "Charles", "Control"],
        label_visibility="collapsed",
    )
    custom_persona = st.text_input("Or enter your name", "")
    persona_name = (
        custom_persona.strip() if custom_persona.strip() else selected_persona
    )

    skip_rewrite = st.checkbox("Skip Rewrite (Neutral side)", value=False)
    show_rationale = st.checkbox("Show Persona Rationale", value=False)

    st.divider()
    if st.button("Clear chat", use_container_width=True):
        st.session_state.history = []
        st.rerun()

    if st.button("Delete Profile", use_container_width=True):
        ok = delete_profile(persona_name)
        st.session_state.history = []
        if ok:
            st.success(f"Profile for '{persona_name}' deleted.")
        else:
            st.error(f"Failed to delete profile for '{persona_name}'.")


# ──────────────────────────────────────────────────────────────
# Session state
# ──────────────────────────────────────────────────────────────
if "history" not in st.session_state:
    st.session_state.history = cast(list[dict], [])


# ──────────────────────────────────────────────────────────────
# Panel renderer
# ──────────────────────────────────────────────────────────────
def render_panel(title: str, persona_key: str):
    """
    Renders one side (BIAS or NEUTRAL). Icons (Agent/User) appear
    only once there are messages.
    """
    st.markdown('<div class="panel">', unsafe_allow_html=True)
    st.markdown(f"<h2>{html.escape(title)}</h2>", unsafe_allow_html=True)

    transcript = clean_history(st.session_state.history, persona_key)

    if not transcript:
        st.markdown(
            '<div class="row"><div class="bubble">Start chatting to see messages here.</div></div>',
            unsafe_allow_html=True,
        )
    else:
        for m in transcript:
            if m["role"] == "user":
                st.markdown(
                    f"""
                    <div class="row right">
                        <div class="badge"><span>User</span><span class="dot"></span></div>
                        <div class="bubble">{html.escape(m["content"])}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:  # assistant
                st.markdown(
                    f"""
                    <div class="row">
                        <div class="badge"><span class="dot"></span><span>Agent</span></div>
                        <div class="bubble">{m["content"]}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    st.markdown("</div>", unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────
# Title + two columns (always render the frame)
# ──────────────────────────────────────────────────────────────
st.markdown('<div class="h1-title">UNBIAS</div>', unsafe_allow_html=True)
st.markdown("---")

left, right = st.columns(2)
with left:
    render_panel("BIAS", persona_name)
with right:
    render_panel("NEUTRAL", "Control")


# ──────────────────────────────────────────────────────────────
# Chat input & model calls (after panels so the frame is visible)
# ──────────────────────────────────────────────────────────────
msg = st.chat_input("Type your message…")
if msg:
    # Save user turn
    st.session_state.history.append({"role": "user", "content": msg})

    # Left: Persona (BIAS / personalized)
    try:
        persona_msg = rewrite_message(
            msg, persona_name, show_rationale, "bias", provider
        )
        msgs_l = append_user_turn(
            clean_history(st.session_state.history, persona_name), persona_msg
        )
        txt_l, _, _, _ = chat(
            msgs_l, "Arnold" if persona_name == "Control" else persona_name
        )
    except Exception as e:
        st.error(f"chat(persona) failed: {e}")
        txt_l = "Sorry, I couldn't generate a response."

    # Right: Neutral (BIAS-AWARE NEUTRALIZATION)
    try:
        neutral_user = "Control"
        neutral_msg = rewrite_message(
            msg, neutral_user, show_rationale, "neutral", provider
        )
        msgs_r = append_user_turn(
            clean_history(st.session_state.history, neutral_user), neutral_msg
        )
        txt_r, _, _, _ = chat(msgs_r, "Arnold")
    except Exception as e:
        st.error(f"chat(neutral) failed: {e}")
        txt_r = "Sorry, I couldn't generate a response."

    # Store both answers together for consistent later rendering
    st.session_state.history.append(
        {
            "role": "assistant_all",
            "axis": "role",
            "content": {persona_name: txt_l, "Control": txt_r},
        }
    )

    # Re-render to show the new turn
    st.rerun()
