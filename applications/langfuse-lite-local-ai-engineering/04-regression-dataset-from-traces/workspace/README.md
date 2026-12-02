# Acme support bot

A small support bot: it classifies a customer ticket, searches the help center,
looks up the order when the ticket is about one, and writes a reply.

```bash
python -m bot.run "Where is my order A-1042?"      # one ticket
python -m bot.run --tickets data/tickets.jsonl      # a batch, one JSON line per ticket
python -m bot.eval                                   # experiment: classification accuracy on data/eval.jsonl
```

Each ticket is traced with the Langfuse Python SDK, configured through the
`LANGFUSE_*` environment variables.

The model is reached at `LLM_BASE_URL` (OpenAI chat-completions API); its
behavior is outside this repo.

| File | |
|---|---|
| `bot/agent.py` | the pipeline: classify, retrieve, look up the order, respond |
| `bot/llm.py` | model calls, traced as generations |
| `bot/kb.py` | help-center articles and search |
| `bot/orders.py` | order lookup in `data/orders.json` |
| `bot/run.py`, `bot/eval.py` | entry points |
