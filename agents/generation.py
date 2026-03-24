"""
GenerationAgent — calls Meshy.ai text-to-3D API, polls for completion,
returns model_url and render_screenshot_url.
Falls back to deterministic mock renders when USE_MOCK_GENERATION is True.
"""

import time
import requests
from state import AgentState
from agents.logger import log_event
import config


def _mock_generate(state: AgentState) -> dict:
    """Return pre-staged mock render URLs indexed by cycle_count."""
    cycle = state.get("cycle_count", 0)
    idx = min(cycle, len(config.MOCK_RENDERS) - 1)
    render_url = config.MOCK_RENDERS[idx]

    time.sleep(1)  # simulate latency  # MOCK

    return {
        "model_url": f"https://mock.meshy.ai/model_{cycle}.glb",
        "render_screenshot_url": render_url,
    }


def _real_generate(prompt: str) -> dict:
    """
    POST to Meshy.ai text-to-3D, then poll until SUCCEEDED or timeout.
    Raises on any unrecoverable API error.
    """
    headers = {
        "Authorization": f"Bearer {config.MESHY_API_KEY}",
        "Content-Type": "application/json",
    }

    # ── Step 1: kick off generation ─────────────────────────────
    create_payload = {
        "mode": "preview",
        "prompt": prompt,
        "art_style": "realistic",
    }

    resp = requests.post(
        f"{config.MESHY_BASE_URL}/text-to-3d",
        json=create_payload,
        headers=headers,
        timeout=30,
    )
    resp.raise_for_status()
    task_id = resp.json().get("result")

    if not task_id:
        raise RuntimeError(f"Meshy returned no task id: {resp.text}")

    # ── Step 2: poll for completion ─────────────────────────────
    elapsed = 0
    while elapsed < config.MESHY_POLL_TIMEOUT:
        time.sleep(config.MESHY_POLL_INTERVAL)
        elapsed += config.MESHY_POLL_INTERVAL

        poll_resp = requests.get(
            f"{config.MESHY_BASE_URL}/text-to-3d/{task_id}",
            headers=headers,
            timeout=30,
        )
        poll_resp.raise_for_status()
        data = poll_resp.json()
        status = data.get("status", "")

        if status == "SUCCEEDED":
            model_urls = data.get("model_urls", {})
            thumbnail = data.get("thumbnail_url", "")
            return {
                "model_url": model_urls.get("glb", model_urls.get("obj", "")),
                "render_screenshot_url": thumbnail,
            }
        if status in ("FAILED", "EXPIRED"):
            raise RuntimeError(f"Meshy task {task_id} ended with status: {status}")

    raise TimeoutError(f"Meshy task {task_id} did not finish within {config.MESHY_POLL_TIMEOUT}s")


# ── LangGraph node function ────────────────────────────────────
def generation_node(state: AgentState) -> dict:
    """LangGraph node: generate 3D asset from current_prompt."""
    prompt = state["current_prompt"]
    cycle = state.get("cycle_count", 0)

    try:
        if config.USE_MOCK_GENERATION:
            result = _mock_generate(state)
            reasoning = "Using mock generation (USE_MOCK_GENERATION=true)"
        else:
            result = _real_generate(prompt)
            reasoning = "Meshy.ai text-to-3D completed successfully"

        log_entries = log_event(
            cycle=cycle,
            agent="GenerationAgent",
            action="GENERATE_3D",
            input_summary=f"prompt='{prompt[:80]}…'" if len(prompt) > 80 else f"prompt='{prompt}'",
            output_summary=f"model_url={result['model_url'][:60]}",
            reasoning=reasoning,
        )

        return {
            "model_url": result["model_url"],
            "render_screenshot_url": result["render_screenshot_url"],
            "audit_log": log_entries,
        }

    except Exception as exc:
        log_entries = log_event(
            cycle=cycle,
            agent="GenerationAgent",
            action="GENERATE_3D_ERROR",
            input_summary=f"prompt='{prompt[:80]}'",
            output_summary=f"error={str(exc)[:120]}",
            reasoning=f"API call failed: {exc}",
        )
        return {
            "model_url": None,
            "render_screenshot_url": None,
            "final_status": "ERROR",
            "audit_log": log_entries,
        }
