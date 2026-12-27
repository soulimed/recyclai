# Assistant Architecture — Phase 6B

Module H (`app.modules.agent`) — evidence-grounded intelligence assistant.

## Pipeline

```text
User message
  → intent detection (rule-based)
  → context resolution (conversation + selected analyses)
  → clarification if analysis required but missing
  → tool plan (read-only)
  → structured retrieval via existing services
  → deterministic answer assembly
  → evidence aggregation
  → answer validation (anti-fabrication)
  → optional LLM polish (wording only, if configured)
  → persist assistant message
```

## Packages

| File | Role |
|---|---|
| `intent.py` | Intent classification |
| `context.py` | Selected BOM / Visual BOM / estimation |
| `retrieval.py` | Intent → tool plan |
| `tools.py` | Read-only wrappers around Phases 1B–6A |
| `evidence.py` | Citation builders |
| `answer_validation.py` | Safeguards |
| `orchestration.py` | Pipeline |
| `service.py` | Conversations + API entry |
| `providers/*` | Optional LLM abstraction |

## Design rules

- Business logic stays out of API routes.
- Tools never write scientific records.
- Exact DB/service records beat approximate text.
- No vector DB required for 6B.
- Deterministic mode works with `llm_provider=none`.
