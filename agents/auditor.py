"""
AuditorAgent — sends the render screenshot to Groq Llama 3.2-Vision,
parses the structured JSON response into audit_result.
"""

import json
import requests as _requests
from state import AgentState
from agents.logger import log_event
import config


import base64

def _call_gemini_vision(image_url: str, cycle: int = 0) -> dict:
    """
    Send image to Gemini 1.5 Flash REST API.
    Returns parsed dict {status, reason, confidence}.
    """
    try:
        img_resp = _requests.get(image_url, timeout=10)
        img_resp.raise_for_status()
        b64_data = base64.b64encode(img_resp.content).decode("utf-8")
        mime_type = img_resp.headers.get("Content-Type", "image/jpeg")
    except Exception as e:
        raise RuntimeError(f"Failed to fetch render image from Meshy ({image_url}): {e}")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{config.VISION_MODEL}:generateContent?key={config.GEMINI_API_KEY}"
    
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": config.AUDITOR_VISION_PROMPT},
                    {
                        "inlineData": {
                            "mimeType": mime_type,
                            "data": b64_data
                        }
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json"
        }
    }

    resp = _requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=60)
    
    try:
        resp.raise_for_status()
    except Exception as e:
        raise RuntimeError(f"Gemini API Error: {e} | Body: {resp.text}")

    raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()

    parsed = json.loads(raw_text)

    # Normalise keys
    return {
        "status": str(parsed.get("status", "FAIL")).upper(),
        "reason": str(parsed.get("reason", "none")).lower().strip(),
        "confidence": float(parsed.get("confidence", 0.0)),
    }


def _mock_audit(cycle: int) -> dict:
    """
    Fallback when GROQ_API_KEY is empty.
    Cycles 0-1 deterministically fail; cycle 2+ passes.
    """
    if cycle == 0:
        return {"status": "FAIL", "reason": "texture_missing", "confidence": 0.82}
    elif cycle == 1:
        return {"status": "FAIL", "reason": "low_poly", "confidence": 0.75}
    else:
        return {"status": "PASS", "reason": "none", "confidence": 0.95}


# ── LangGraph node function ────────────────────────────────────
def auditor_node(state: AgentState) -> dict:
    """LangGraph node: audit the render screenshot via Vision LLM."""
    image_url = state.get("render_screenshot_url")
    cycle = state.get("cycle_count", 0)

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
            "audit_result": {"status": "FAIL", "reason": "geometry_broken", "confidence": 0.0},
            "audit_log": log_entries,
        }

    try:
        if config.GEMINI_API_KEY:
            result = _call_gemini_vision(image_url, cycle)
            reasoning = f"Gemini 1.5-Flash returned {result['status']} (confidence={result['confidence']})"
        else:
            result = _mock_audit(cycle)  # MOCK
            reasoning = f"MOCK audit (no GEMINI_API_KEY): cycle {cycle} → {result['status']}"

        log_entries = log_event(
            cycle=cycle,
            agent="AuditorAgent",
            action="AUDIT_RENDER",
            input_summary=f"render_url={image_url[:80]}",
            output_summary=f"status={result['status']}, reason={result['reason']}, conf={result['confidence']}",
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
            "audit_result": {"status": "FAIL", "reason": "geometry_broken", "confidence": 0.0},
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
            "audit_result": {"status": "FAIL", "reason": "geometry_broken", "confidence": 0.0},
            "audit_log": log_entries,
        }
