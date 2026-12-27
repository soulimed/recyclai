# Assistant Provider Configuration — Phase 6B

## Defaults

| Variable | Default | Meaning |
|---|---|---|
| `LLM_PROVIDER` | `none` | `none` \| `openai` \| `openai_compatible` |
| `OPENAI_API_KEY` | empty | Required only if provider ≠ none |
| `LLM_MODEL` | `gpt-4o-mini` | Model id |
| `LLM_BASE_URL` | empty → OpenAI public API | OpenAI-compatible base |
| `LLM_TIMEOUT_SECONDS` | `30` | HTTP timeout |
| `ASSISTANT_ENABLE_LLM_POLISH` | `false` | If true **and** key set, polish wording only |

## Behaviour

- With `llm_provider=none`, all answers are deterministic from tools/DB.
- LLM polish may rephrase only; validation strips unsafe invented claims.
- No silent network calls; no hardcoded keys; no auto model downloads.
- Provider status is exposed at `GET /api/v1/assistant/capabilities`.

## Example (optional)

```env
LLM_PROVIDER=openai_compatible
OPENAI_API_KEY=sk-...
LLM_MODEL=gpt-4o-mini
ASSISTANT_ENABLE_LLM_POLISH=true
```
