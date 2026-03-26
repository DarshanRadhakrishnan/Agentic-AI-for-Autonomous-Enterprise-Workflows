"""
CorrectionAgent — rewrites the generation prompt based on the specific
failure reason using the Correction Strategy Map.
"""

from state import AgentState
from agents.logger import log_event
import config


def _build_corrected_prompt(current_prompt: str, reason: str, flaw_description: str = "") -> str:
    """
    Apply the correction strategy map for known reason codes.
    If no match is found (dynamic free-text reason), append the
    flaw_description directly so the generator knows what to fix.
    """
    fix = config.CORRECTION_STRATEGIES.get(reason)
    if fix:
        return f"{current_prompt}, {fix}"
    if flaw_description:
        return f"{current_prompt}, fix: {flaw_description}"
    return f"{current_prompt}, {config.CORRECTION_FALLBACK}"


# ── LangGraph node function ────────────────────────────────────
def correction_node(state: AgentState) -> dict:
    """LangGraph node: rewrite prompt targeting the auditor's failure reason."""
    old_prompt = state["current_prompt"]
    audit = state.get("audit_result") or {}
    reason = audit.get("reason", "unknown")
    flaw_description = audit.get("flaw_description", "")
    cycle = state.get("cycle_count", 0)

    new_prompt = _build_corrected_prompt(old_prompt, reason, flaw_description)

    log_entries = log_event(
        cycle=cycle,
        agent="CorrectionAgent",
        action="REWRITE_PROMPT",
        input_summary=f"reason={reason}, flaw='{flaw_description[:50]}', old_prompt='{old_prompt[:50]}'",
        output_summary=f"new_prompt='{new_prompt[:80]}'",
        reasoning=(
            f"Applied static strategy for '{reason}'" if config.CORRECTION_STRATEGIES.get(reason)
            else f"No static strategy for '{reason}'; appended flaw description to prompt"
        ),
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
