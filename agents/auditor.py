"""
AuditorAgent — sends the render screenshot to Gemini Vision,
parses the structured JSON response into audit_result.

NEW: Dynamically builds the vision prompt using context-aware
qa_criteria from the CriteriaAgent, and captures a free-text
flaw_description in addition to the structured reason field.
"""

import json
import requests as _requests
import base64
from state import AgentState
from agents.logger import log_event
import config


# ── Default fallback criteria (used if state has none) ─────────
_DEFAULT_CRITERIA = [
    "Are all parts of the object present and intact?",
    "Are the textures and materials correct and complete?",
    "Is the geometry clean with no broken faces?",
    "Are the colors accurate?",
    "Is the mesh density adequate (no obvious low-poly artifacts)?",
]


def _build_vision_prompt(criteria: list) -> str:
    """Build the dynamic vision prompt by injecting the QA checklist."""
    numbered = "\n".join(f"  {i+1}. {q}" for i, q in enumerate(criteria))
    return config.AUDITOR_VISION_PROMPT_BASE.format(criteria_list=numbered)


def _call_gemini_vision(image_url: str, criteria: list, cycle: int = 0) -> dict:
    """
    Send image + dynamic QA checklist to Gemini Vision REST API.
    Returns parsed dict {status, reason, flaw_description, confidence}.
    """
    try:
        img_resp = _requests.get(image_url, timeout=10)
        img_resp.raise_for_status()
        b64_data = base64.b64encode(img_resp.content).decode("utf-8")
        mime_type = img_resp.headers.get("Content-Type", "image/jpeg")
    except Exception as e:
        raise RuntimeError(f"Failed to fetch render image ({image_url}): {e}")

    vision_prompt = _build_vision_prompt(criteria)

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{config.VISION_MODEL}:generateContent?key={config.GEMINI_API_KEY}"
    )

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": vision_prompt},
                    {
                        "inlineData": {
                            "mimeType": mime_type,
                            "data": b64_data,
                        }
                    },
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json",
        },
    }

    resp = _requests.post(
        url,
        json=payload,
        headers={"Content-Type": "application/json"},
        timeout=60,
    )

    try:
        resp.raise_for_status()
    except Exception as e:
        raise RuntimeError(f"Gemini API Error: {e} | Body: {resp.text}")

    raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    parsed = json.loads(raw_text)

    return {
        "status": str(parsed.get("status", "FAIL")).upper(),
        "reason": str(parsed.get("reason", "none")).lower().strip(),
        "flaw_description": str(parsed.get("flaw_description", "")).strip(),
        "confidence": float(parsed.get("confidence", 0.0)),
    }


def _mock_audit(cycle: int) -> dict:
    """
    Deterministic mock for when GEMINI_API_KEY is absent.
    Cycles 0-1 fail with different reasons; cycle 2+ passes.
    """
    if cycle == 0:
        return {
            "status": "FAIL",
            "reason": "texture_missing",
            "flaw_description": "The surface appears untextured — flat grey material with no detail.",
            "confidence": 0.82,
        }
    elif cycle == 1:
        return {
            "status": "FAIL",
            "reason": "low_poly",
            "flaw_description": "Visible polygon facets on curved surfaces; mesh density too low.",
            "confidence": 0.75,
        }
    else:
        return {
            "status": "PASS",
            "reason": "none",
            "flaw_description": "",
            "confidence": 0.95,
        }


# ── LangGraph node function ────────────────────────────────────
def auditor_node(state: AgentState) -> dict:
    """LangGraph node: audit the render screenshot via Vision LLM."""
    image_url = state.get("render_screenshot_url")
    cycle = state.get("cycle_count", 0)
    criteria = state.get("qa_criteria") or _DEFAULT_CRITERIA

    if not image_url:
        log_entries = log_event(
            cycle=cycle,
            agent="AuditorAgent",
            action="AUDIT_SKIP",
            input_summary="render_screenshot_url is None",
            output_summary="status=FAIL, reason=no_render",
            reasoning="No render available to audit; marking as FAIL",
        )
        return {
            "audit_result": {
                "status": "FAIL",
                "reason": "geometry_broken",
                "flaw_description": "No render screenshot was produced by the generator.",
                "confidence": 0.0,
            },
            "audit_log": log_entries,
        }

    try:
        if config.GEMINI_API_KEY:
            result = _call_gemini_vision(image_url, criteria, cycle)
            reasoning = (
                f"Gemini Vision returned {result['status']} "
                f"(confidence={result['confidence']}) against {len(criteria)} dynamic criteria"
            )
        else:
            result = _mock_audit(cycle)
            reasoning = f"MOCK audit (no GEMINI_API_KEY): cycle {cycle} → {result['status']}"

        log_entries = log_event(
            cycle=cycle,
            agent="AuditorAgent",
            action="AUDIT_RENDER",
            input_summary=f"render_url={image_url[:80]}, criteria_count={len(criteria)}",
            output_summary=(
                f"status={result['status']}, reason={result['reason']}, "
                f"conf={result['confidence']}, flaw='{result['flaw_description'][:60]}'"
            ),
            reasoning=reasoning,
        )

        return {
            "audit_result": result,
            "audit_log": log_entries,
        }

    except json.JSONDecodeError as exc:
        log_entries = log_event(
            cycle=cycle,
            agent="AuditorAgent",
            action="AUDIT_PARSE_ERROR",
            input_summary=f"render_url={image_url[:80]}",
            output_summary=f"JSONDecodeError: {str(exc)[:100]}",
            reasoning="Vision model returned non-JSON; defaulting to FAIL",
        )
        return {
            "audit_result": {
                "status": "FAIL",
                "reason": "geometry_broken",
                "flaw_description": "Could not parse the vision model's response.",
                "confidence": 0.0,
            },
            "audit_log": log_entries,
        }

    except Exception as exc:
        log_entries = log_event(
            cycle=cycle,
            agent="AuditorAgent",
            action="AUDIT_ERROR",
            input_summary=f"render_url={image_url[:80]}",
            output_summary=f"error={str(exc)[:120]}",
            reasoning=f"Audit failed in AuditorAgent node: {exc}",
        )
        return {
            "audit_result": {
                "status": "FAIL",
                "reason": "geometry_broken",
                "flaw_description": f"Audit error: {str(exc)[:80]}",
                "confidence": 0.0,
            },
            "audit_log": log_entries,
        }
