# 🛡️ LLM Guardrails Gateway

A production-ready **FastAPI middleware layer** that sits between your client and any LLM API, enforcing input/output safety and compliance rules, with zero-downtime policy hot-reload.

The gateway provides a centralized security and governance layer for applications using Large Language Models (LLMs), supporting multiple LLM providers, configurable guardrails, policy enforcement, rate limiting, cost tracking, authentication, monitoring, and audit capabilities.

---

## Architecture

```text
Client
  │
  ▼
POST /v1/chat
  │
  ├─► INPUT GUARDRAILS
  │     ├─ Jailbreak / prompt-injection detection
  │     │   └─ Regex patterns from rules.yaml
  │     │
  │     └─ PII detection & redaction
  │         ├─ Credit card validation using Luhn algorithm
  │         ├─ SSN detection
  │         ├─ Email detection
  │         └─ Phone detection
  │
  │         ├─► BLOCKED
  │         │     └─ Return blocked response
  │         │
  │         └─► PII REDACTED
  │               └─ Continue with cleaned prompt
  │
  ├─► LLM CALL
  │     ├─ Gemini
  │     ├─ OpenAI
  │     ├─ Anthropic
  │     ├─ Ollama
  │     └─ Mock
  │
  ├─► OUTPUT GUARDRAILS
  │     ├─ JSON Schema validation
  │     ├─ Toxicity / content check
  │     └─ On-topic validation
  │
  │         ├─► PASS
  │         │     └─ Return response
  │         │
  │         └─► FAIL
  │               ├─ Retry with corrective instructions
  │               └─ Fallback if retry fails
  │
  └─► Return
        ├─ status
        ├─ output
        ├─ violations[]
        └─ retry_count