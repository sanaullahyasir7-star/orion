# 🧠 ORION — Autonomous AI Engineering Control Center

**ORION is an autonomous AI research platform that experiments on, evaluates, and improves a target RAG (Retrieval-Augmented Generation) system — then reports its findings to a human-gated control center.**

🔴 **LIVE DEMO:** https://orion-api.gentlegrass-5e9822c8.westus2.azurecontainerapps.io/
🔑 Demo login: `admin` / `admin123`

![Python](https://img.shields.io/badge/Python-3.12-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-blue) ![Azure](https://img.shields.io/badge/Deployed%20on-Azure%20Container%20Apps-0078D4) ![CI/CD](https://img.shields.io/badge/CI%2FCD-GitHub%20Actions-2088FF)

---

## 🎯 What ORION Does

ORION acts like a junior AI engineer working in a continuous loop:

1. **🔍 Investigate** — opens a research investigation on the target RAG system.
2. **💡 Hypothesize** — proposes concrete improvements (e.g., *"switch BM25 → hybrid retrieval"*, *"raise top_k from 2 → 4"*).
3. **🧪 Experiment** — runs each hypothesis against an evaluation dataset and measures **Retrieval Recall** and **Answer F1**.
4. **🧠 Remember** — stores results in long-term research memory so failed ideas are never repeated.
5. **🚪 Ask Permission** — findings surface in the Control Center, but **nothing deploys without human approval** (Human-in-the-Loop gate).

## 📈 Autonomous Experiment Results (live in the dashboard)

| Experiment | Change | Retrieval Recall | Answer F1 | Status |
|---|---|---|---|---|
| `EXP-hybrid-retrieval` | retriever: `bm25 → hybrid` | **0.556 → 0.889** (+33.3%) | **0.643 → 0.795** (+15.2%) | ✅ SUCCESS |
| `EXP-topk-4` | `top_k: 2 → 4` | 0.556 → 0.778 (+22.2%) | 0.643 → 0.643 | ✅ SUCCESS |

## 🏗️ Architecture

```
   git push                build Docker image               deploy
 ┌──────────  ────────►  ┌────────────────┐  ────────►  ┌───────────────┐
 │  GitHub  │             │ GitHub Actions │             │     GHCR      │
 └──────────┘             └────────────────┘             └───────┬───────┘
                                                                 │ pull
                                                        ┌────────▼────────┐
   Browser ────── HTTPS ──────────────────────────────► │ Azure Container │
  (Control Center)                                       │ Apps (FastAPI)  │
                                                        └────────┬────────┘
                                                                 │ SQLAlchemy
                                                        ┌────────▼────────┐
                                                        │ Azure PostgreSQL│
                                                        │ Flexible Server │
                                                        └─────────────────┘
```

**Stack:** Python 3.12 · FastAPI · SQLAlchemy · PostgreSQL · Docker · GitHub Actions · GHCR · Azure Container Apps · bcrypt/JWT auth · rank-bm25 · OpenAI

## ✨ Key Features

-  **Autonomous research loop** — investigate → hypothesize → experiment → remember.
- 📊 **Live Control Center** — real-time RAG health metrics (Recall, F1, latency, cost).
- 🚦 **Human Approval Gate** — `DEPLOY_REQUIRES_APPROVAL` permission model; the AI proposes, humans dispose.
- 🔐 **Secure by default** — bcrypt-hashed credentials, JWT sessions, env-driven config.
- 🐳 **Fully containerized** — one Dockerfile, reproducible everywhere.
- ⚙️ **True CI/CD** — every `git push` builds a Docker image and deploys to Azure automatically.
- ☁️ **Cloud-native persistence** — experiments run locally or in CI write straight to Azure PostgreSQL.

## 🗂️ Project Structure

```
ORION/
├── src/orion/
│   ├── api.py            # FastAPI app + Control Center dashboard
│   ├── core/             # orchestrator, config, database, models
├── scripts/
│   ├── run_investigation.py   # open a new investigation
│   ├── run_hypotheses.py      # AI designs hypotheses
│   ├── run_experiments.py     # run + score experiments
│   ├── run_critique.py        # critique results
│   ├── run_validation.py      # validate wins
│   ├── run_memory.py          # persist research memory
│   └── run_baseline_eval.py   # baseline RAG evaluation
├── evaluation/           # eval datasets & scorers
├── tests/                # pytest suite
├── .github/workflows/deploy.yml  # CI/CD → GHCR → Azure
├── Dockerfile
└── pyproject.toml
```

## 🚀 Run It Yourself

```powershell
# 1. Clone & setup
git clone https://github.com/sanaullahyasir7-star/orion.git
cd orion
python -m venv .venv

# 2. Point at any Postgres (or omit for local SQLite)
$env:DATABASE_URL="postgresql://user:pass@host:5432/postgres?sslmode=require"
$env:PYTHONPATH="src"

# 3. Run the autonomous loop
.\.venv\Scripts\python.exe scripts\run_investigation.py
.\.venv\Scripts\python.exe scripts\run_experiments.py
.\.venv\Scripts\python.exe scripts\run_memory.py

# 4. Launch the Control Center
.\.venv\Scripts\python.exe -m uvicorn orion.api:app --app-dir src --port 8000
```

## ☁️ Deployment Pipeline

1. `git push` → GitHub Actions builds the Docker image.
2. Image pushed to **GitHub Container Registry** (GHCR).
3. **Azure Container Apps** pulls the image and rolls out a new revision.
4. Health probes verify; traffic shifts to the new revision automatically.

## 🧑‍💻 Author

**Sanaullah Yasir** — built end-to-end: AI research loop, FastAPI backend, dashboard UI, Docker, CI/CD, and Azure cloud infrastructure.

---
*ORION proposes. Humans approve.* 🚦