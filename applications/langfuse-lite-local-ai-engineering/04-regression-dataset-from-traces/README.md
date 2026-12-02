# Turn failing traces into a regression dataset

A smaller version of the bot fails on some tickets. The task: find exactly the failing tickets, turn them into a `regressions` dataset whose items link to the traces they came from, and run a baseline experiment on it, without fixing the bot yet.

## What the agent did with langfuse-lite

1. Ran the tickets and listed the failures with `langfuse-lite observations --level ERROR`.
2. Opened the failing traces with `langfuse-lite tree <trace id> --io` and found the same error in all three: lowercase order numbers that the lookup doesn't match.
3. Created the dataset with the Langfuse SDK, one item per failing ticket with its source trace id, ran a baseline experiment with an `order_found` score, and checked both with `langfuse-lite sql` and `langfuse-lite runs`.

**Result:** A `regressions` dataset with exactly the 3 failing tickets, each linked to its trace, and a baseline run scoring 0, ready to show when a fix lands. The bot is unchanged, so there is no diff. 6 tool calls, 33 s, $0.11.

Read the whole session in [TRAJECTORY.md](./TRAJECTORY.md).

## Files

- `workspace/`: the bot before the agent's session
- `PROMPT.md`: the prompt the agent got
- `TRAJECTORY.md`: the session, readable
- `trajectory.json`: the full session (ATIF)

To run it yourself, see [Run an example yourself](../README.md#run-an-example-yourself).
