"""
AVAV State Schema — LangGraph shared state definition.
All agents read from and write to this TypedDict.
"""

from typing import TypedDict, Optional, Annotated
import operator


class AgentState(TypedDict):
    # ── User Input ──────────────────────────────────────────────
    input_prompt: str                          # Original prompt, never mutated

    # ── Active Prompt ───────────────────────────────────────────
    current_prompt: str                        # Mutated by CorrectionAgent each cycle
    refined_prompt: Optional[str]              # LLM-expanded prompt used on Cycle 0

    # ── Generation Outputs ──────────────────────────────────────
    model_url: Optional[str]                   # URL to the 3D model asset
    render_screenshot_url: Optional[str]       # 2D render for the Vision auditor

    # ── QA Criteria (context-aware, generated once per run) ────
    qa_criteria: Optional[list]                # Object-specific checklist from CriteriaAgent

    # ── Auditor Outputs ─────────────────────────────────────────
    audit_result: Optional[dict]               # {status, reason, flaw_description, confidence}

    # ── Correction Trail ────────────────────────────────────────
    correction_history: Annotated[list, operator.add]  # [{cycle, old_prompt, new_prompt, reason}]

    # ── Lifecycle ───────────────────────────────────────────────
    cycle_count: int                           # Starts 0, incremented by CorrectionAgent
    final_status: str                          # APPROVED | FAILED_MAX_RETRIES | RUNNING | ERROR

    # ── Audit Trail (append-only) ──────────────────────────────
    audit_log: Annotated[list, operator.add]   # Structured JSON log entries for UI + disk
