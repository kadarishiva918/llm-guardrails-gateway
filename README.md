# LLM Guardrails Gateway

A production-oriented **FastAPI middleware layer** between your clients and LLM providers—enforcing input/output safety, YAML-driven policies, audit logging, rate limits, and cost tracking—with a portfolio-ready React dashboard.

**Live demo (GitHub Pages):** [https://kadarishiva918.github.io/llm-guardrails-gateway/](https://kadarishiva918.github.io/llm-guardrails-gateway/)

The live site runs in **demo mode** with realistic mock data so you can explore the full UI without a backend. Connect your own API via `VITE_API_URL` when deploying elsewhere.

---

## Screenshots

| Overview | Playground | Violations |
|----------|------------|------------|
| _Add screenshot_ | _Add screenshot_ | _Add screenshot_ |

---

## Features

- **Input guardrails** — jailbreak / prompt-injection patterns, PII detection & redaction
- **Policy engine** — hot-reloadable YAML rules, multi-policy support, form + code editor in UI
- **Output guardrails** — JSON schema validation, toxicity checks, on-topic enforcement with retry/fallback
- **Multi-provider LLM routing** — Gemini, OpenAI, Anthropic, Ollama, mock
- **Enterprise extras** — JWT auth, RBAC, PostgreSQL audit trail, Redis rate limiting, Prometheus metrics
- **Dashboard** — KPIs, playground pipeline visualization, violations table, analytics charts
- **Demo mode** — static hosting on GitHub Pages with mock data for recruiters and reviewers

---

## Architecture

```mermaid
flowchart LR
  subgraph Client
    UI[React Dashboard]
    APP[Your App]
  end
  subgraph Gateway["FastAPI Gateway"]
    IN[Input Guardrails]
    POL[Policy Engine]
    LLM[LLM Router]
    OUT[Output Guardrails]
    AUD[Audit / Analytics]
  end
  UI -->|HTTPS| IN
  APP -->|POST /v1/chat| IN
  IN --> POL --> LLM --> OUT --> AUD
  LLM --> Gemini & OpenAI & Anthropic & Ollama
```

```text
Client → POST /v1/chat
  ├─ Input guardrails (jailbreak, PII)
  ├─ Policy check (rules.yaml)
  ├─ LLM call (provider router)
  ├─ Output guardrails (schema, toxicity, topics)
  └─ Response { status, output, violations[], retry_count }
```

---

## Local development

### Backend

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env          # configure DB, JWT, LLM keys
uvicorn app.main:app --reload --port 8000
```

API docs: [http://localhost:8000/docs](http://localhost:8000/docs)

### Frontend

```bash
cd frontend
npm install
copy .env.example .env          # optional: VITE_API_URL=http://localhost:8000
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). The Vite dev server proxies `/v1`, `/auth`, `/admin`, and `/health` to port `8000`.

Default seed admin (first startup): `admin` / `ChangeMe123!`

---

## GitHub Pages deployment

1. In the repo: **Settings → Pages → Build and deployment → Source:** choose **GitHub Actions** (not “Deploy from branch / root”).
2. Push to `main`. The workflow `.github/workflows/deploy-pages.yml` builds `frontend/` with:
   - `base: /llm-guardrails-gateway/`
   - `VITE_DEMO_MODE=true` for mock data on the public site
3. Site URL: `https://<user>.github.io/llm-guardrails-gateway/`

To point the UI at a hosted backend, set `VITE_API_URL` in the workflow build step and add your Pages origin to backend `CORS_ORIGINS` (see `.env.example`).

---

## Environment variables

| Variable | Where | Description |
|----------|--------|-------------|
| `CORS_ORIGINS` | Backend `.env` | Include `https://kadarishiva918.github.io` for Pages |
| `VITE_API_URL` | Frontend | Backend origin (empty = same-origin / proxy) |
| `VITE_DEMO_MODE` | Frontend | `true` forces mock data |

---

## License

MIT — see [LICENSE](LICENSE).
