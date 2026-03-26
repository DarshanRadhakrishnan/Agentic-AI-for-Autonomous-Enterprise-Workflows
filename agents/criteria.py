"""
CriteriaAgent — runs once before the first generation to produce a
context-aware QA checklist tailored to the specific product prompt.

Uses the Groq LLM (text model) to generate 4-6 object-specific
visual inspection questions. Falls back to a generic checklist if
the API call fails or GROQ_API_KEY is absent.
"""

import json
import requests as _requests
from state import AgentState
from agents.logger import log_event
import config

# ── Default fallback checklist ──────────────────────────────────
_DEFAULT_CRITERIA = [
    "Are all parts of the object present and intact?",
    "Are the textures and materials correct and complete?",
    "Is the geometry clean with no broken or inverted faces?",
    "Are the colors accurate to what is expected?",
    "Is the overall mesh density adequate (no obvious low-poly artifacts)?",
]


def _call_groq_for_criteria(prompt: str) -> list[str]:
    """
    Call Groq LLM to generate object-specific QA criteria as a JSON array.
    Returns a list[str] of inspection questions.
    """
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {config.GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": config.TEXT_MODEL,
        "messages": [
            {"role": "system", "content": config.QA_CRITERIA_PROMPT},
            {"role": "user", "content": f'Product description: "{prompt}"'},
        ],
        "temperature": 0.3,
        "max_tokens": 300,
    }

    resp = _requests.post(url, json=payload, headers=headers, timeout=30)
    resp.raise_for_status()

    raw = resp.json()["choices"][0]["message"]["content"].strip()

    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    criteria = json.loads(raw)
    if not isinstance(criteria, list):
        raise ValueError("LLM did not return a JSON array")

    return [str(item) for item in criteria]


# ── LangGraph node function ─────────────────────────────────────
def criteria_node(state: AgentState) -> dict:
    """
    LangGraph node: generate a context-aware QA checklist for the product.
    Runs once as the first node in the graph.
    """
    prompt = state["input_prompt"]
    cycle = state.get("cycle_count", 0)

    try:
        if config.GROQ_API_KEY:
            criteria = _call_groq_for_criteria(prompt)
            reasoning = f"Generated {len(criteria)} context-aware QA criteria for: '{prompt[:60]}'"
        else:
            criteria = _DEFAULT_CRITERIA
            reasoning = "GROQ_API_KEY absent — using default generic QA criteria"

        log_entries = log_event(
            cycle=cycle,
            agent="CriteriaAgent",
            action="GENERATE_QA_CRITERIA",
            input_summary=f"input_prompt='{prompt[:80]}'",
            output_summary=f"{len(criteria)} criteria: {criteria[0][:60]}...",
            reasoning=reasoning,
        )

        return {
            "qa_criteria": criteria,
            "audit_log": log_entries,
        }

    except Exception as exc:
        log_entries = log_event(
            cycle=cycle,
            agent="CriteriaAgent",
            action="GENERATE_QA_CRITERIA_FALLBACK",
            input_summary=f"input_prompt='{prompt[:80]}'",
            output_summary=f"fallback to {len(_DEFAULT_CRITERIA)} generic criteria",
            reasoning=f"API call failed ({exc}); using default checklist",
        )

        return {
            "qa_criteria": _DEFAULT_CRITERIA,
            "audit_log": log_entries,
        }
