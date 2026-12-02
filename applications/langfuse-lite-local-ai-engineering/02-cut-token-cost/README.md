# Find where the tokens go

The bot's model bill more than doubled since the last release. The task: cut prompt tokens per ticket by at least half without changing any reply, word for word, and show the before and after in langfuse-lite.

## What the agent did with langfuse-lite

1. Ran the tickets and summed token usage per generation name with `langfuse-lite sql`: 16 tickets made 40 `respond` calls carrying 13,130 of the 14,384 prompt tokens.
2. Traced it to `max_tokens: 16` ("keep replies short and cheap"): replies were cut off, and every continuation re-sent the whole prompt.
3. Raised `max_tokens` to 256, recorded the same tickets as a `before` and an `after` experiment run, and lined them up with `langfuse-lite compare`: same replies, 16 `respond` calls instead of 40.

**Result:** Prompt tokens per ticket 899 → 395 (−56%), cost per run $0.0384 → $0.0182, replies byte-identical. 7 tool calls, 43 s, $0.12.

Read the whole session in [TRAJECTORY.md](./TRAJECTORY.md).

## Files

- `workspace/`: the bot before the agent's session
- `PROMPT.md`: the prompt the agent got
- `TRAJECTORY.md`: the session, readable
- `trajectory.json`: the full session (ATIF)
- `agent.diff`: the agent's changes to `workspace/`

To run it yourself, see [Run an example yourself](../README.md#run-an-example-yourself).
