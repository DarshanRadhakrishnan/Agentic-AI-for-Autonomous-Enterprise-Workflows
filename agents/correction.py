"""
CorrectionAgent — rewrites the generation prompt based on the specific
failure reason using the Correction Strategy Map.
"""

from state import AgentState
from agents.logger import log_event
import config


def _build_corrected_prompt(current_prompt: str, reason: str) -> str:
    """
    Apply the correction strategy map.  Always appends to the ORIGINAL
    tokens so the prompt doesn't drift away from user intent.
    """
    fix = config.CORRECTION_STRATEGIES.get(reason, config.CORRECTION_FALLBACK)
    return f"{current_prompt}, {fix}"


# ── LangGraph node function ────────────────────────────────────
def correction_node(state: AgentState) -> dict:
    """LangGraph node: rewrite prompt targeting the auditor's failure reason."""
    old_prompt = state["current_prompt"]
    audit = state.get("audit_result") or {}
    reason = audit.get("reason", "unknown")
    cycle = state.get("cycle_count", 0)

    new_prompt = _build_corrected_prompt(old_prompt, reason)

    log_entries = log_event(
        cycle=cycle,
        agent="CorrectionAgent",
        action="REWRITE_PROMPT",
        input_summary=f"reason={reason}, old_prompt='{old_prompt[:60]}'",
        output_summary=f"new_prompt='{new_prompt[:80]}'",
        reasoning=f"Applied strategy for '{reason}': appended targeted fix to prompt",
    )

    return {
        "current_prompt": new_prompt,
        "cycle_count": cycle + 1,
        "correction_history": [
            {
                "cycle": cycle,
                "old_prompt": old_prompt,
                "new_prompt": new_prompt,
                "reason": reason,
            }
        ],
        "audit_log": log_entries,
    }
