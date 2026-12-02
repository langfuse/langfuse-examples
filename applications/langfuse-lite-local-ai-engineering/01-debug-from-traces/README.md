# Debug wrong replies from traces

Some customers who ask about their order get "Sorry, I couldn't find your order" although the order exists. The code looks fine, and the workspace README blames the PII filter, which is not the cause. The problem only shows in what the model returns at runtime.

## What the agent did with langfuse-lite

1. Started `langfuse-lite serve`, ran all tickets, and listed the failing tool calls with `langfuse-lite observations --type TOOL --level ERROR --io`: `lookup_order` failed with `unknown order B2017` and `unknown order a-1077`.
2. Read the raw `extract` generations with `langfuse-lite observations --name extract --io` and found two causes: the model writes order numbers the way the customer did (`a-1077`, `B2017`), and for long tickets it wraps its JSON in a code fence, which the parser drops, so no lookup happens at all.
3. Fixed both in `bot/extract.py` (strip the fence, normalize the order number), re-ran the tickets, and checked in langfuse-lite that the new run has no `lookup_order` errors.

**Result:** Every ticket about an existing order now gets its status; no other reply changed. 6 tool calls, 32 s, $0.07.

Read the whole session in [TRAJECTORY.md](./TRAJECTORY.md).

## Files

- `workspace/`: the bot before the agent's session
- `PROMPT.md`: the prompt the agent got
- `TRAJECTORY.md`: the session, readable
- `trajectory.json`: the full session (ATIF)
- `agent.diff`: the agent's changes to `workspace/`

To run it yourself, see [Run an example yourself](../README.md#run-an-example-yourself).
