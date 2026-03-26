"""
AVAV Streamlit Demo UI
─────────────────────────────────────────────
Left panel  : product prompt input + Run button
Center      : live-updating System Trace Table
Right panel : final render / model preview
Bottom      : downloadable audit_trail.json
"""

import sys
import json
from pathlib import Path

# Ensure project root importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st
import streamlit.components.v1 as components
from agents.orchestrator import build_graph

# ── Page Config ──────────────────────────────────────────────────
st.set_page_config(
    page_title="AVAV — Autonomous Visual Asset Validator",
    page_icon="🔍",
    layout="wide",
)

# ── Custom Styling ───────────────────────────────────────────────
st.markdown("""
<style>
    .block-container { padding-top: 1.5rem; }
    .badge-approved { background: #22c55e; color: white; padding: 6px 18px;
        border-radius: 6px; font-weight: 700; font-size: 1.1rem; }
    .badge-failed { background: #ef4444; color: white; padding: 6px 18px;
        border-radius: 6px; font-weight: 700; font-size: 1.1rem; }
    .badge-running { background: #3b82f6; color: white; padding: 6px 18px;
        border-radius: 6px; font-weight: 700; font-size: 1.1rem; }
</style>
""", unsafe_allow_html=True)

st.title("🔍 AVAV — Autonomous Visual Asset Validator")
st.caption("Self-correcting multi-agent pipeline for enterprise 3D QA · Zero human involvement after Step 1")

# ── Sidebar / Left Input ────────────────────────────────────────
with st.sidebar:
    st.header("⚙️ Pipeline Input")
    prompt = st.text_area(
        "Product Prompt",
        value="A modern minimalist wooden dining chair",
        height=100,
    )
    run_btn = st.button("🚀 Run AVAV", type="primary", use_container_width=True)
    st.markdown("---")
    st.markdown(
        "**How it works:** The pipeline generates a 3D model, audits it with "
        "Llama 3.2-Vision, and auto-corrects up to 3 times until the asset passes QA."
    )

# ── Main Layout ─────────────────────────────────────────────────
col_trace, col_result = st.columns([3, 2])

with col_trace:
    st.subheader("📋 Live System Trace")
    trace_container = st.empty()

with col_result:
    st.subheader("🖼️ Asset Preview")
    image_container = st.empty()
    status_container = st.empty()
    cycle_container = st.empty()

st.markdown("---")
download_section = st.empty()

# ── Pipeline Execution ──────────────────────────────────────────
if run_btn:
    initial_state = {
        "input_prompt": prompt,
        "current_prompt": prompt,
        "refined_prompt": None,
        "model_url": None,
        "render_screenshot_url": None,
        "qa_criteria": None,
        "audit_result": None,
        "correction_history": [],
        "cycle_count": 0,
        "final_status": "RUNNING",
        "audit_log": [],
    }

    graph = build_graph()
    accumulated_logs: list[dict] = []
    last_model_url: str | None = None
    last_status = "RUNNING"
    last_cycle = 0

    # Stream events — each yields one node's state update
    for event in graph.stream(initial_state):
        node_name = list(event.keys())[0]
        node_output = event[node_name]

        # Accumulate logs
        if "audit_log" in node_output:
            accumulated_logs.extend(node_output["audit_log"])

        # Track latest model URL
        if node_output.get("model_url"):
            last_model_url = node_output["model_url"]

        # Track status
        if node_output.get("final_status"):
            last_status = node_output["final_status"]
        if "cycle_count" in node_output:
            last_cycle = node_output["cycle_count"]

        # ── Live-update trace table ──
        if accumulated_logs:
            table_data = []
            for entry in accumulated_logs:
                table_data.append({
                    "Timestamp": entry.get("timestamp", "")[:19],
                    "Cycle": entry.get("cycle", ""),
                    "Agent": entry.get("agent", ""),
                    "Action": entry.get("action", ""),
                    "Reasoning": entry.get("reasoning", "")[:70],
                })
            trace_container.dataframe(table_data, use_container_width=True, hide_index=True)

        # ── Live-update 3D model via HTML ──
        if last_model_url:
            viewer_html = f"""
            <script type="module" src="https://ajax.googleapis.com/ajax/libs/model-viewer/3.4.0/model-viewer.min.js"></script>
            <model-viewer 
                src="{last_model_url}" 
                auto-rotate 
                camera-controls 
                style="width: 100%; height: 400px; background-color: #2b2b2b; border-radius: 8px;">
            </model-viewer>
            """
            image_container.empty() # clear any old render
            with image_container:
                components.html(viewer_html, height=420)

        # ── Live status badge ──
        if last_status == "RUNNING":
            status_container.markdown(f'<span class="badge-running">⏳ RUNNING — Cycle {last_cycle}</span>', unsafe_allow_html=True)
        elif last_status == "APPROVED":
            status_container.markdown('<span class="badge-approved">✅ APPROVED</span>', unsafe_allow_html=True)
        elif last_status == "FAILED_MAX_RETRIES":
            status_container.markdown('<span class="badge-failed">❌ FAILED — Max Retries</span>', unsafe_allow_html=True)
        else:
            status_container.markdown(f'<span class="badge-failed">⚠️ {last_status}</span>', unsafe_allow_html=True)

        cycle_container.metric("Correction Cycles", last_cycle)

    # ── Final status after stream ends ──
    if last_status == "APPROVED":
        status_container.markdown('<span class="badge-approved">✅ APPROVED</span>', unsafe_allow_html=True)
    elif last_status == "FAILED_MAX_RETRIES":
        status_container.markdown('<span class="badge-failed">❌ FAILED — Max Retries Exhausted</span>', unsafe_allow_html=True)

    # ── Download button ──
    if accumulated_logs:
        audit_json = json.dumps(accumulated_logs, indent=2)
        log_path = Path("logs")
        log_path.mkdir(exist_ok=True)
        (log_path / "audit_trail.json").write_text(audit_json)

        download_section.download_button(
            label="📥 Download audit_trail.json",
            data=audit_json,
            file_name="audit_trail.json",
            mime="application/json",
            use_container_width=True,
        )
