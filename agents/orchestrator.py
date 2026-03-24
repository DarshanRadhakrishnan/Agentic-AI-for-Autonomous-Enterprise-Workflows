"""
OrchestratorAgent — builds the LangGraph StateGraph, wires edges,
and provides the routing function that enforces retry limits.
"""

from langgraph.graph import StateGraph, END
from state import AgentState
from agents.generation import generation_node
from agents.auditor import auditor_node
from agents.correction import correction_node
from agents.logger import log_event
import config


# ── Routing logic ──────────────────────────────────────────────
def _route_after_audit(state: AgentState) -> str:
    """
    Decide what happens after the AuditorAgent runs.
    Returns a node name or END.
    """
    audit = state.get("audit_result") or {}
    status = audit.get("status", "FAIL")
    cycle = state.get("cycle_count", 0)

    if status == "PASS":
        return "approve"
    if cycle >= config.MAX_RETRIES:
        return "reject"
    return "correction"


# ── Terminal nodes ─────────────────────────────────────────────
def approve_node(state: AgentState) -> dict:
    """Mark pipeline as APPROVED."""
    cycle = state.get("cycle_count", 0)
    log_entries = log_event(
        cycle=cycle,
        agent="OrchestratorAgent",
        action="APPROVE",
        input_summary=f"audit_status=PASS",
        output_summary="final_status=APPROVED",
        reasoning="Render passed visual QA — asset approved for catalogue",
    )
    return {"final_status": "APPROVED", "audit_log": log_entries}


def reject_node(state: AgentState) -> dict:
    """Mark pipeline as FAILED_MAX_RETRIES."""
    cycle = state.get("cycle_count", 0)
    log_entries = log_event(
        cycle=cycle,
        agent="OrchestratorAgent",
        action="REJECT",
        input_summary=f"cycle_count={cycle}, max_retries={config.MAX_RETRIES}",
        output_summary="final_status=FAILED_MAX_RETRIES",
        reasoning="Exhausted all correction cycles — escalate to human reviewer",
    )
    return {"final_status": "FAILED_MAX_RETRIES", "audit_log": log_entries}


# ── Graph builder ──────────────────────────────────────────────
def build_graph():
    """
    Construct and compile the LangGraph StateGraph.

    Topology:
        generation ──► auditor ──► (conditional)
                                       ├─ PASS ──► approve ──► END
                                       ├─ FAIL & cycles left ──► correction ──► generation
                                       └─ FAIL & max retries ──► reject ──► END
    """
    graph = StateGraph(AgentState)

    # Named nodes (match agent names exactly)
    graph.add_node("generation", generation_node)
    graph.add_node("auditor", auditor_node)
    graph.add_node("correction", correction_node)
    graph.add_node("approve", approve_node)
    graph.add_node("reject", reject_node)

    # Edges
    graph.set_entry_point("generation")
    graph.add_edge("generation", "auditor")

    graph.add_conditional_edges(
        "auditor",
        _route_after_audit,
        {
            "correction": "correction",
            "approve": "approve",
            "reject": "reject",
        },
    )

    graph.add_edge("correction", "generation")  # retry loop
    graph.add_edge("approve", END)
    graph.add_edge("reject", END)

    return graph.compile()
