# unbias_app.py
from typing import cast
import html
import base64
import os
import streamlit as st

# Your existing project imports
from gateway_client import delete_profile, ingest_and_rewrite
from llm import chat, set_model
from model_config import MODEL_CHOICES, MODEL_TO_PROVIDER


# ──────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────
def get_image_base64(image_path: str) -> str:
    """Convert image to base64 for embedding in CSS"""
    try:
        if os.path.exists(image_path):
            with open(image_path, "rb") as img_file:
                return base64.b64encode(img_file.read()).decode()
    except Exception as e:
        print(f"Error loading image {image_path}: {e}")
    return ""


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
st.set_page_config(page_title="OMNIMIND", layout="wide")

# Load images as base64
user_img_path = os.path.join(os.path.dirname(__file__), "assets", "img", "jing.jpg")
agent_img_path = os.path.join(os.path.dirname(__file__), "assets", "img", "mascot.jpg")
mascot_img_path = os.path.join(os.path.dirname(__file__), "assets", "img", "mascot.jpg")

user_img_base64 = get_image_base64(user_img_path)
agent_img_base64 = get_image_base64(agent_img_path)
mascot_img_base64 = get_image_base64(mascot_img_path)

# Build CSS with embedded images
user_bg = (
    f"background-image: url('data:image/jpeg;base64,{user_img_base64}');"
    if user_img_base64
    else "background:#d9d9d9;"
)
agent_bg = (
    f"background-image: url('data:image/jpeg;base64,{agent_img_base64}');"
    if agent_img_base64
    else "background:#d9d9d9;"
)

PANEL_CSS = f"""
<style>
/* Dark Theme - Modern & Classy */
header, .stApp {{ 
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  color: #e4e4e7;
}}

/* Override Streamlit default styles */
.stApp, [data-testid="stAppViewContainer"] {{
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
}}

/* Top header bar */
[data-testid="stHeader"] {{
  background: rgba(26, 26, 46, 0.95) !important;
  border-bottom: 1px solid rgba(102, 126, 234, 0.2) !important;
  backdrop-filter: blur(10px) !important;
}}

[data-testid="stHeader"] .decoration {{
  background: rgba(26, 26, 46, 0.95) !important;
}}

/* Main content area */
[data-testid="stMain"] {{
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%) !important;
}}

/* Footer and other elements */
footer, [data-testid="stFooter"] {{
  background: rgba(26, 26, 46, 0.95) !important;
  color: #a5b4fc !important;
  border-top: 1px solid rgba(102, 126, 234, 0.2) !important;
}}

/* Status indicators */
[data-testid="stStatusWidget"] {{
  background: rgba(30, 30, 46, 0.8) !important;
  border: 1px solid rgba(102, 126, 234, 0.3) !important;
  color: #e4e4e7 !important;
}}

/* Title styling */
.h1-title {{ 
  text-align:center; 
  letter-spacing:.08em; 
  font-size:48px; 
  margin:6px 0 24px 0;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  font-weight: 700;
  text-shadow: 0 0 30px rgba(102, 126, 234, 0.3);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
}}

.title-logo {{
  width: 100px;
  height: 100px;
  border-radius: 50px;
  box-shadow: 0 4px 12px rgba(102, 126, 234, 0.3);
  border: 2px solid rgba(102, 126, 234, 0.4);
}}

/* Panel styling - Dark cards */
.panel {{
  background: rgba(30, 30, 46, 0.6);
  backdrop-filter: blur(10px);
  border-radius:16px; 
  padding:32px; 
  min-height:540px; 
  position:relative;
  border: 1px solid rgba(102, 126, 234, 0.2);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
}}

.panel h2 {{ 
  font-size:32px; 
  margin:0 0 24px 0; 
  letter-spacing:.06em;
  color: #a5b4fc;
  font-weight: 600;
}}

/* Message rows */
.row {{ 
  display:flex; 
  align-items:center; 
  margin:20px 0; 
  animation: fadeIn 0.3s ease-in;
}}
.row.right {{ justify-content:flex-end; }}

@keyframes fadeIn {{
  from {{ opacity: 0; transform: translateY(10px); }}
  to {{ opacity: 1; transform: translateY(0); }}
}}

/* Message bubbles - Dark theme */
.bubble {{
  max-width:70%; 
  padding:14px 18px; 
  border-radius:16px;
  background: rgba(51, 51, 71, 0.8);
  border: 1px solid rgba(102, 126, 234, 0.15);
  line-height:1.5;
  color: #e4e4e7;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2);
  backdrop-filter: blur(10px);
}}

/* Badge styling */
.badge {{ 
  display:flex; 
  align-items:center; 
  gap:10px; 
  margin: 0 10px; 
  color: #a5b4fc; 
  font-size:13px;
  font-weight: 500;
  letter-spacing: 0.5px;
}}

/* Profile images - Enhanced */
.dot {{ 
  width:50px; 
  height:50px; 
  border-radius:50%;  
  display:inline-block;
  background-size: cover;
  background-position: center;
  border: 3px solid rgba(102, 126, 234, 0.4);
  box-shadow: 0 4px 12px rgba(102, 126, 234, 0.3),
              0 0 20px rgba(102, 126, 234, 0.2);
  transition: all 0.3s ease;
}}

.dot:hover {{
  transform: scale(1.05);
  border-color: rgba(102, 126, 234, 0.6);
  box-shadow: 0 6px 16px rgba(102, 126, 234, 0.4),
              0 0 30px rgba(102, 126, 234, 0.3);
}}

.dot.user {{ {user_bg} }}
.dot.agent {{ {agent_bg} }}

/* Divider styling */
hr {{
  border: none;
  height: 1px;
  background: linear-gradient(90deg, 
    transparent 0%, 
    rgba(102, 126, 234, 0.3) 50%, 
    transparent 100%);
  margin: 20px 0;
}}

/* Input field styling */
[data-testid="stChatInput"], 
[data-testid="textInputRootElement"],
[data-testid="stTextInput"] input,
[data-testid="stChatInputContainer"] {{
  background: rgba(30, 30, 46, 0.8) !important;
  border: 1px solid rgba(102, 126, 234, 0.3) !important;
  border-radius: 12px !important;
  color: #e4e4e7 !important;
}}

/* Chat input container */
[data-testid="stChatInputContainer"] {{
  background: rgba(26, 26, 46, 0.9) !important;
  border-top: 1px solid rgba(102, 126, 234, 0.2) !important;
  padding: 16px !important;
}}

/* Input placeholder text */
[data-testid="stChatInput"] input::placeholder,
[data-testid="stTextInput"] input::placeholder {{
  color: #a5b4fc !important;
  opacity: 0.7 !important;
}}

/* Send button styling */
[data-testid="stChatInput"] button {{
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
  border: none !important;
  border-radius: 8px !important;
  color: white !important;
}}

/* Sidebar styling */
[data-testid="stSidebar"] {{
  background: rgba(26, 26, 46, 0.95) !important;
  border-right: 1px solid rgba(102, 126, 234, 0.2);
}}

[data-testid="stSidebar"] .stSelectbox, 
[data-testid="stSidebar"] .stTextInput {{
  background: rgba(30, 30, 46, 0.6);
  border-radius: 8px;
}}

/* Button styling */
button[kind="primary"], 
button[kind="secondary"],
button {{
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
  border: none !important;
  border-radius: 8px !important;
  color: white !important;
  font-weight: 500 !important;
  transition: all 0.3s ease !important;
}}

button[kind="primary"]:hover, 
button[kind="secondary"]:hover,
button:hover {{
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(102, 126, 234, 0.4) !important;
}}

/* Control buttons styling */
.stButton > button {{
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
  border: none !important;
  border-radius: 8px !important;
  color: white !important;
  font-weight: 500 !important;
  transition: all 0.3s ease !important;
  margin: 4px 0 !important;
}}

.stButton > button:hover {{
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(102, 126, 234, 0.4) !important;
}}

/* Scrollbar styling */
::-webkit-scrollbar {{
  width: 10px;
  height: 10px;
}}

::-webkit-scrollbar-track {{
  background: rgba(30, 30, 46, 0.4);
  border-radius: 10px;
}}

::-webkit-scrollbar-thumb {{
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 10px;
}}

::-webkit-scrollbar-thumb:hover {{
  background: linear-gradient(135deg, #764ba2 0%, #667eea 100%);
}}

/* Additional Streamlit elements */
[data-testid="stDecoration"] {{
  background: rgba(26, 26, 46, 0.95) !important;
}}

/* Tooltips and popovers */
[data-testid="stTooltip"] {{
  background: rgba(30, 30, 46, 0.95) !important;
  border: 1px solid rgba(102, 126, 234, 0.3) !important;
  color: #e4e4e7 !important;
}}

/* Selectbox and dropdown styling */
[data-testid="stSelectbox"] > div > div {{
  background: rgba(30, 30, 46, 0.8) !important;
  border: 1px solid rgba(102, 126, 234, 0.3) !important;
  color: #e4e4e7 !important;
}}

[data-testid="stSelectbox"] .stSelectboxLabel {{
  color: #a5b4fc !important;
}}

/* Metric styling */
[data-testid="metric-container"] {{
  background: rgba(30, 30, 46, 0.6) !important;
  border: 1px solid rgba(102, 126, 234, 0.2) !important;
  border-radius: 8px !important;
  color: #e4e4e7 !important;
}}

/* Progress bars */
[data-testid="stProgress"] > div > div > div {{
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
}}

/* Error and success messages */
.stAlert {{
  background: rgba(30, 30, 46, 0.9) !important;
  border: 1px solid rgba(102, 126, 234, 0.3) !important;
  color: #e4e4e7 !important;
}}

/* Expander styling */
[data-testid="stExpander"] {{
  background: rgba(30, 30, 46, 0.6) !important;
  border: 1px solid rgba(102, 126, 234, 0.2) !important;
  border-radius: 8px !important;
}}

[data-testid="stExpander"] summary {{
  color: #a5b4fc !important;
}}

/* File uploader */
[data-testid="stFileUploader"] {{
  background: rgba(30, 30, 46, 0.6) !important;
  border: 1px solid rgba(102, 126, 234, 0.3) !important;
  border-radius: 8px !important;
}}

/* Tabs */
[data-testid="stTabs"] > div > div {{
  background: rgba(26, 26, 46, 0.95) !important;
}}

[data-testid="stTabs"] button {{
  color: #a5b4fc !important;
}}

[data-testid="stTabs"] button[aria-selected="true"] {{
  color: #e4e4e7 !important;
  border-bottom: 2px solid #667eea !important;
}}

/* Global text color override */
body, html, .stApp, [data-testid="stAppViewContainer"] {{
  color: #e4e4e7 !important;
}}

/* Override any remaining white backgrounds */
* {{
  background-color: inherit !important;
}}

/* Specific overrides for stubborn elements */
.stApp > div:first-child {{
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%) !important;
}}

/* Chat input specific styling */
.stChatInput {{
  background: rgba(26, 26, 46, 0.9) !important;
  border-top: 1px solid rgba(102, 126, 234, 0.2) !important;
}}

.stChatInput > div {{
  background: rgba(30, 30, 46, 0.8) !important;
  border: 1px solid rgba(102, 126, 234, 0.3) !important;
  border-radius: 12px !important;
  color: #e4e4e7 !important;
}}

/* Text input styling */
.stTextInput > div > div > input {{
  background: rgba(30, 30, 46, 0.8) !important;
  border: 1px solid rgba(102, 126, 234, 0.3) !important;
  color: #e4e4e7 !important;
  border-radius: 8px !important;
}}

.stTextInput > div > div > input::placeholder {{
  color: #a5b4fc !important;
  opacity: 0.7 !important;
}}

/* Force dark theme on all input elements */
input, textarea, select {{
  background: rgba(30, 30, 46, 0.8) !important;
  border: 1px solid rgba(102, 126, 234, 0.3) !important;
  color: #e4e4e7 !important;
}}

/* Override any remaining light elements */
.white, .light, [style*="background: white"], [style*="background-color: white"] {{
  background: rgba(30, 30, 46, 0.8) !important;
  color: #e4e4e7 !important;
}}

/* Video styling */
.stVideo {{
  border-radius: 12px !important;
  overflow: hidden !important;
  margin: 16px 0 !important;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3) !important;
  border: 2px solid rgba(102, 126, 234, 0.2) !important;
}}

/* Video container within panels */
.panel video {{
  width: 100% !important;
  max-height: 200px !important;
  object-fit: cover !important;
  border-radius: 8px !important;
}}

/* Comprehensive Video Control Hiding */
.stVideo video::-webkit-media-controls {{
  display: none !important;
}}

.stVideo video::-webkit-media-controls-panel {{
  display: none !important;
}}

.stVideo video::-webkit-media-controls-play-button {{
  display: none !important;
}}

.stVideo video::-webkit-media-controls-timeline {{
  display: none !important;
}}

.stVideo video::-webkit-media-controls-current-time-display {{
  display: none !important;
}}

.stVideo video::-webkit-media-controls-time-remaining-display {{
  display: none !important;
}}

.stVideo video::-webkit-media-controls-mute-button {{
  display: none !important;
}}

.stVideo video::-webkit-media-controls-volume-slider {{
  display: none !important;
}}

.stVideo video::-webkit-media-controls-fullscreen-button {{
  display: none !important;
}}

.stVideo video::-webkit-media-controls-overlay-play-button {{
  display: none !important;
}}

/* Hide controls for all video elements */
video::-webkit-media-controls {{
  display: none !important;
}}

video::-webkit-media-controls-panel {{
  display: none !important;
}}

video::-webkit-media-controls-play-button {{
  display: none !important;
}}

video::-webkit-media-controls-timeline {{
  display: none !important;
}}

video::-webkit-media-controls-current-time-display {{
  display: none !important;
}}

video::-webkit-media-controls-time-remaining-display {{
  display: none !important;
}}

video::-webkit-media-controls-mute-button {{
  display: none !important;
}}

video::-webkit-media-controls-volume-slider {{
  display: none !important;
}}

video::-webkit-media-controls-fullscreen-button {{
  display: none !important;
}}

video::-webkit-media-controls-overlay-play-button {{
  display: none !important;
}}

/* Additional video control hiding */
video::-webkit-media-controls-enclosure {{
  display: none !important;
}}

video::-webkit-media-controls-start-playback-button {{
  display: none !important;
}}

/* Make videos non-interactive and seamless */
video {{
  pointer-events: none !important;
  user-select: none !important;
  -webkit-user-select: none !important;
  -moz-user-select: none !important;
  -ms-user-select: none !important;
}}

/* Hide any remaining control elements */
.stVideo {{
  pointer-events: none !important;
}}

.stVideo video {{
  pointer-events: none !important;
  outline: none !important;
  border: none !important;
}}

/* Ensure videos are muted and loop seamlessly */
video[autoplay] {{
  muted: true !important;
}}

/* Additional control hiding for Streamlit videos */
.stVideo {{
  position: relative !important;
}}

.stVideo::after {{
  content: "" !important;
  position: absolute !important;
  top: 0 !important;
  left: 0 !important;
  right: 0 !important;
  bottom: 0 !important;
  background: transparent !important;
  z-index: 1 !important;
  pointer-events: none !important;
}}

/* Hide Streamlit video container controls */
.stVideo > div {{
  overflow: hidden !important;
}}

/* Ensure video plays and loops */
.stVideo video {{
  autoplay: true !important;
  loop: true !important;
  muted: true !important;
  playsinline: true !important;
}}
</style>
"""
st.markdown(PANEL_CSS, unsafe_allow_html=True)

# Add JavaScript for video control management
st.markdown(
    """
<script>
// Wait for page to load
document.addEventListener('DOMContentLoaded', function() {
    // Function to hide video controls and ensure autoplay
    function setupVideos() {
        const videos = document.querySelectorAll('video');
        videos.forEach(function(video) {
            // Hide controls
            video.controls = false;
            video.setAttribute('controls', 'false');
            
            // Ensure autoplay, loop, and muted
            video.autoplay = true;
            video.loop = true;
            video.muted = true;
            video.playsInline = true;
            
            // Try to play the video
            video.play().catch(function(error) {
                console.log('Autoplay prevented:', error);
                // If autoplay fails, try again after user interaction
                document.addEventListener('click', function() {
                    video.play();
                }, { once: true });
            });
            
            // Hide any control elements that might appear
            const observer = new MutationObserver(function(mutations) {
                mutations.forEach(function(mutation) {
                    if (mutation.type === 'childList') {
                        const controls = video.querySelectorAll('[class*="control"], [class*="Control"]');
                        controls.forEach(function(control) {
                            control.style.display = 'none';
                        });
                    }
                });
            });
            
            observer.observe(video.parentElement, { childList: true, subtree: true });
        });
    }
    
    // Run immediately
    setupVideos();
    
    // Run again after a short delay to catch dynamically loaded videos
    setTimeout(setupVideos, 1000);
    
    // Run when Streamlit reruns
    const observer = new MutationObserver(function(mutations) {
        mutations.forEach(function(mutation) {
            if (mutation.type === 'childList') {
                setupVideos();
            }
        });
    });
    
    observer.observe(document.body, { childList: true, subtree: true });
});
</script>
""",
    unsafe_allow_html=True,
)


# ──────────────────────────────────────────────────────────────
# Configuration (Sidebar removed - using defaults)
# ──────────────────────────────────────────────────────────────
# Default model and persona settings
model_id = MODEL_CHOICES[0]  # Default to first model
provider = MODEL_TO_PROVIDER[model_id]
set_model(model_id)
persona_name = "Charlie"  # Default persona
skip_rewrite = False
show_rationale = False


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
    # st.markdown('<div class="panel">', unsafe_allow_html=True)

    # Add video above the title
    video_path = None
    if title == "BIAS":
        video_path = os.path.join(os.path.dirname(__file__), "assets", "yellow.mp4")
    elif title == "NEUTRAL":
        video_path = os.path.join(os.path.dirname(__file__), "assets", "multi.mp4")

    if video_path and os.path.exists(video_path):
        # Use st.video with all necessary attributes for seamless playback
        st.video(video_path, loop=True, autoplay=True, muted=True)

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
                        <div class="badge"><span>User</span><span class="dot user"></span></div>
                        <div class="bubble">{html.escape(m["content"])}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:  # assistant
                st.markdown(
                    f"""
                    <div class="row">
                        <div class="badge"><span class="dot agent"></span><span>Agent</span></div>
                        <div class="bubble">{m["content"]}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    st.markdown("</div>", unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────
# Title + Control buttons + two columns (always render the frame)
# ──────────────────────────────────────────────────────────────
st.markdown(
    f'<div class="h1-title">'
    f'<img src="data:image/jpeg;base64,{mascot_img_base64}" class="title-logo" alt="OMNIMIND Logo">'
    f"OMNIMIND"
    f"</div>",
    unsafe_allow_html=True,
)

# Add control buttons in a horizontal layout
col1, col2, col3, col4, col5 = st.columns([1, 1, 1, 1, 2])
# with col1:
#     if st.button("Clear Chat", use_container_width=True):
#         st.session_state.history = []
#         st.rerun()
# with col2:
#     if st.button("Delete Profile", use_container_width=True):
#         ok = delete_profile(persona_name)
#         st.session_state.history = []
#         if ok:
#             st.success(f"Profile for '{persona_name}' deleted.")
#         else:
#             st.error(f"Failed to delete profile for '{persona_name}'.")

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
