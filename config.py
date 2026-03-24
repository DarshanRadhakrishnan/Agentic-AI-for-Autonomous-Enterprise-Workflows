"""
AVAV Configuration — API keys, retry limits, thresholds, prompts.
All keys loaded from .env via python-dotenv.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── API Keys ────────────────────────────────────────────────────
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
MESHY_API_KEY: str = os.getenv("MESHY_API_KEY", "")
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")

# ── Retry / Orchestration ──────────────────────────────────────
MAX_RETRIES: int = 5

# ── Model Settings ──────────────────────────────────────────
VISION_MODEL: str = "gemini-2.5-flash"
TEXT_MODEL: str = "llama-3.3-70b-versatile"

# ── Meshy.ai Config ─────────────────────────────────────────────
MESHY_BASE_URL: str = "https://api.meshy.ai/openapi/v2"
MESHY_POLL_INTERVAL: int = 5   # seconds between status polls
MESHY_POLL_TIMEOUT: int = 300  # max seconds to wait for generation

# ── Use mock generation (set True when Meshy free tier is slow) ─
USE_MOCK_GENERATION: bool = os.getenv("USE_MOCK_GENERATION", "true").lower() == "true"

# ── Auditor Vision Prompt ──────────────────────────────────────
AUDITOR_VISION_PROMPT: str = (
    "You are a 3D asset quality inspector for an enterprise e-commerce platform. "
    "Analyze this rendered 3D model screenshot. Check for: missing textures, "
    "low-polygon artifacts, broken geometry, incorrect colors, incomplete structure. "
    'Respond ONLY in this JSON format, no other text:\n'
    '{"status": "PASS" or "FAIL", "reason": "one of: texture_missing | '
    'low_poly | wrong_color | geometry_broken | none", "confidence": 0.0-1.0}'
)

# ── Correction Strategy Map ────────────────────────────────────
CORRECTION_STRATEGIES: dict[str, str] = {
    "texture_missing": "with high-detail PBR textures, 4K resolution",
    "low_poly": "increase mesh density, subdivision level 3, smooth shading",
    "wrong_color": "match exact brand color palette, photorealistic material",
    "geometry_broken": "watertight mesh, no inverted normals, manifold geometry",
}
CORRECTION_FALLBACK: str = "high quality, production-ready, enterprise 3D asset"

# ── Mock Render URLs (deterministic failures for demo) ──────────
MOCK_RENDERS: list[str] = [
    # Cycle 0 — obviously broken texture (Wikimedia public domain low-poly)
    "https://upload.wikimedia.org/wikipedia/commons/thumb/4/4d/Suzanne_blender.png/480px-Suzanne_blender.png",
    # Cycle 1 — mediocre quality
    "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a7/Camponotus_flavomarginatus_ant.jpg/640px-Camponotus_flavomarginatus_ant.jpg",
    # Cycle 2 — clean 3D render (will pass)
    "https://upload.wikimedia.org/wikipedia/commons/thumb/e/eb/Ash_Tree_-_geograph.org.uk_-_590710.jpg/640px-Ash_Tree_-_geograph.org.uk_-_590710.jpg",
]
