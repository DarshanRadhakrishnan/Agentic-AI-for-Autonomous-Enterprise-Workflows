# AVAV — Autonomous Visual Asset Validator

## Why This Exists (Avataar.ai Pitch)

When enterprises like IKEA or Samsung digitize product catalogues at scale, every 3D asset must pass strict visual QA — correct textures, clean geometry, accurate colours, proper mesh density. Today this is a **manual bottleneck**: human artists inspect thousands of renders, reject failures, rewrite prompts, and regenerate. AVAV eliminates that bottleneck with a **self-correcting multi-agent pipeline** that generates, audits, and fixes 3D assets autonomously. A human supplies the product prompt once; from that point on, the system runs a closed Generate → Audit → Correct loop up to 3 times, producing a production-ready asset **with a full auditable decision trail** — zero human involvement after Step 1.

---

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌──────────────────┐
│ Generation  │────▸│   Auditor    │────▸│  Orchestrator    │
│  Agent      │     │ (Llama 3.2   │     │  (route / halt)  │
│ (Meshy.ai)  │◂────│   Vision)    │     └──────────────────┘
└─────────────┘     └──────────────┘              │
       ▲                                          │ FAIL & cycles left
       │            ┌──────────────┐              │
       └────────────│  Correction  │◂─────────────┘
                    │   Agent      │
                    └──────────────┘
```

- **Orchestrator** — LangGraph StateGraph with conditional routing & retry cap (3 cycles).
- **GenerationAgent** — Meshy.ai text-to-3D (mock fallback for demos).
- **AuditorAgent** — Groq Llama 3.2-Vision evaluates render quality.
- **CorrectionAgent** — Strategy-map prompt rewriter targeting specific failure reasons.
- **AuditLogger** — Dual-write to in-memory state + disk (Loguru JSON).

---

## Quick Start

### 1. Get Free API Keys

| Service | Free Tier | Link |
|---------|-----------|------|
| **Groq** | Free — generous rate limits | https://console.groq.com |
| **Meshy.ai** | Free trial — 10 credits | https://www.meshy.ai |

### 2. Setup

```bash
# Clone
git clone <repo-url> && cd Agentic-AI-for-Autonomous-Enterprise-Workflows

# Create virtual environment
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/Mac: source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure API keys
# Edit .env and add your keys:
#   GROQ_API_KEY=gsk_...
#   MESHY_API_KEY=msy_...
#   USE_MOCK_GENERATION=true   (set false for real Meshy.ai calls)
```

### 3. Run (CLI)

```bash
python main.py "A sleek modern office desk lamp"
```

### 4. Run (Streamlit Demo)

```bash
streamlit run demo/app.py
```

---

## Project Structure

```
├── main.py                 # CLI entry point
├── state.py                # LangGraph shared state schema
├── config.py               # API keys, prompts, strategy map
├── agents/
│   ├── orchestrator.py     # Graph topology & routing
│   ├── generation.py       # Meshy.ai caller + mock
│   ├── auditor.py          # Groq Vision caller + JSON parser
│   ├── correction.py       # Strategy-map prompt rewriter
│   └── logger.py           # Loguru dual-write audit logger
├── demo/
│   └── app.py              # Streamlit live demo UI
├── logs/
│   └── audit_trail.json    # Auto-generated runtime logs
├── requirements.txt
└── .env                    # API keys (gitignored)
```

## Evaluation Criteria Coverage

| Criterion | How AVAV Addresses It |
|-----------|----------------------|
| **Depth of Autonomy** | Human only supplies the prompt. Full Generate→Audit→Correct loop is autonomous. |
| **Error Recovery** | Up to 3 correction cycles with targeted strategy-map fixes per failure reason. |
| **Auditability** | Every agent action logged with timestamp, cycle, agent, action, reasoning — dual-written to state + disk. |
| **Real-World Applicability** | Directly models Avataar.ai's enterprise 3D QA pipeline at IKEA/Samsung scale. |
