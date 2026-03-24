"""
AuditLogger — writes every agent action to both in-memory state AND disk.
Each entry follows the schema:
{
  "timestamp": "ISO8601",
  "cycle": int,
  "agent": str,
  "action": str,
  "input_summary": str,
  "output_summary": str,
  "reasoning": str
}
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from loguru import logger as _loguru

# ── Disk log setup ──────────────────────────────────────────────
LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)
AUDIT_FILE = LOG_DIR / "audit_trail.json"

# Remove default loguru handler; add our JSON-line file sink
_loguru.remove()
_loguru.add(
    str(AUDIT_FILE),
    format="{message}",
    serialize=False,
    level="INFO",
    rotation="10 MB",
)
# Keep stderr for dev debugging
_loguru.add("sys.stderr", level="DEBUG", format="{time} | {level} | {message}")


def log_event(
    *,
    cycle: int,
    agent: str,
    action: str,
    input_summary: str,
    output_summary: str,
    reasoning: str,
) -> list[dict]:
    """
    Build one audit-log entry, write it to disk via Loguru, and return it
    as a **one-element list** so LangGraph's ``Annotated[list, operator.add]``
    can concatenate it into ``state["audit_log"]``.
    """
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "cycle": cycle,
        "agent": agent,
        "action": action,
        "input_summary": input_summary,
        "output_summary": output_summary,
        "reasoning": reasoning,
    }

    # Disk write (Loguru)
    _loguru.info(json.dumps(entry))

    # Return as list for LangGraph state append
    return [entry]
