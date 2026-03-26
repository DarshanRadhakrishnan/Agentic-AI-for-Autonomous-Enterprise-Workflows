"""
AVAV - Autonomous Visual Asset Validator
CLI entry point: runs the full pipeline once and prints the System Trace Table.
"""

import json
import sys
import io
from pathlib import Path

# Force UTF-8 stdout on Windows to avoid cp1252 encoding crashes
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# Ensure project root is on sys.path so absolute imports resolve
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agents.orchestrator import build_graph


def run_pipeline(prompt: str) -> dict:
    """Execute the full AVAV pipeline and return final state."""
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

    # Stream lets us see intermediate node outputs
    final_state = None
    for event in graph.stream(initial_state):
        node = list(event.keys())[0]
        print(f"  > [{node}] completed")
        final_state = event[node]

    # The last state snapshot from stream may be partial; invoke for full state
    full_state = graph.invoke(initial_state)
    return full_state


def print_trace_table(state: dict) -> None:
    """Pretty-print the audit trail as a System Trace Table."""
    logs = state.get("audit_log", [])
    if not logs:
        print("  (no audit entries)")
        return

    # Header
    print(f"{'Timestamp':<28} {'Cycle':>5}  {'Agent':<20} {'Action':<25} {'Reasoning'}")
    print("-" * 120)
    for entry in logs:
        ts = entry.get("timestamp", "")[:26]
        cy = entry.get("cycle", "?")
        ag = entry.get("agent", "")[:20]
        ac = entry.get("action", "")[:25]
        rs = entry.get("reasoning", "")[:60]
        print(f"{ts:<28} {cy:>5}  {ag:<20} {ac:<25} {rs}")


if __name__ == "__main__":
    prompt = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "A modern minimalist wooden dining chair"

    print("=" * 60)
    print("  AVAV - Autonomous Visual Asset Validator")
    print("=" * 60)
    print(f"\n  Input prompt: \"{prompt}\"\n")

    state = run_pipeline(prompt)

    print(f"\n{'=' * 60}")
    print(f"  Final Status : {state.get('final_status', 'UNKNOWN')}")
    print(f"  Cycles Used  : {state.get('cycle_count', '?')}")
    print(f"  Model URL    : {state.get('model_url', 'N/A')}")
    print(f"{'=' * 60}\n")

    print("-- System Trace Table " + "-" * 38)
    print_trace_table(state)

    # Dump full audit log as JSON
    log_path = Path("logs") / "audit_trail.json"
    log_path.parent.mkdir(exist_ok=True)
    with open(log_path, "w") as f:
        json.dump(state.get("audit_log", []), f, indent=2)
    print(f"\n  [OK] Full audit trail written to {log_path}")
