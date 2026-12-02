# Improve a prompt with experiments

The category the bot extracts is often wrong. The task: measure it with the experiment in `bot/eval.py`, find out which tickets fail and why, improve the extraction to an accuracy of at least 0.85, and confirm with a new run, without changing the dataset or the evaluators.

## What the agent did with langfuse-lite

1. Ran the experiment and listed it with `langfuse-lite runs`: accuracy 0.56 on 16 items.
2. Compared the run item by item with `langfuse-lite compare` and read the model's raw outputs with `langfuse-lite sql`: the model answers with its own words (`login`, `delivery`, `payments`, `returns`), which the bot maps to `other`.
3. Rewrote the extraction prompt to define the five labels and added a small synonym map, re-ran the experiment, and checked the new run with `langfuse-lite runs`.

**Result:** Accuracy 0.56 → 1.00 on the dataset (the hidden check on held-out tickets also passed). The agent notes that 16 items is a small set. 4 tool calls, 27 s, $0.06.

Read the whole session in [TRAJECTORY.md](./TRAJECTORY.md).

## Files

- `workspace/`: the bot before the agent's session
- `PROMPT.md`: the prompt the agent got
- `TRAJECTORY.md`: the session, readable
- `trajectory.json`: the full session (ATIF)
- `agent.diff`: the agent's changes to `workspace/`

To run it yourself, see [Run an example yourself](../README.md#run-an-example-yourself).
