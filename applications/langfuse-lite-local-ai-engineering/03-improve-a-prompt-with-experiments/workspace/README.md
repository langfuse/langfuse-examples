# Acme support bot

A support bot for the Acme online store. For every ticket it removes personal
data, extracts the category and the order number with a small model, searches
the help center, looks up the order and writes a reply that cites its sources.

```bash
python -m bot.run "Where is my order A-1042?"      # one ticket
python -m bot.run --tickets data/tickets.jsonl      # a batch, one JSON line per ticket
python -m bot.eval                                   # experiment: category accuracy on data/eval.jsonl
```

Each ticket is traced with the Langfuse Python SDK, configured through the
`LANGFUSE_*` environment variables.

The models are reached at `LLM_BASE_URL` (OpenAI chat-completions API); their
behavior is outside this repo.

| File | |
|---|---|
| `bot/agent.py` | the pipeline: redact, extract, retrieve, look up the order, respond |
| `bot/extract.py` | category and order number from the ticket (JSON from the model) |
| `bot/guardrails.py` | removes card numbers and email addresses before anything reaches a model |
| `bot/llm.py` | model calls, traced as generations; continues replies cut off at `max_tokens` |
| `bot/config.py` | models, sampling, limits |
| `bot/kb.py` | help-center articles and search |
| `bot/orders.py` | order lookup in `data/orders.json` |
| `bot/run.py`, `bot/eval.py` | entry points |

## Troubleshooting notes

- **Order lookups:** the PII filter in `bot/guardrails.py` once redacted order
  numbers along with card numbers; if lookups fail, check it first.
- **Cost:** most of each prompt is the system prompt and the help-center
  articles (`TOP_K` in `bot/config.py`).
- **Categories:** the labels in `EXTRACT_PROMPT` must match `CATEGORIES`.
