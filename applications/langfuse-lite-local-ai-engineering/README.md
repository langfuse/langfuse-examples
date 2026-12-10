# Local AI engineering with langfuse-lite: four agent trajectories

[langfuse-lite](https://github.com/langfuse/langfuse-lite) is a local Langfuse for tracing and experiment runs: one process, one SQLite file, the Langfuse SDKs unchanged. A coding agent can start it with one command, needs no account or keys, and reads the results back from the shell.

This folder shows four recorded sessions of a coding agent (Claude Code) using langfuse-lite to debug, measure and improve a small LLM app. Each folder has the starting code, the prompt, the full trajectory and the agent's diff, so you can read what the agent did and reproduce it locally.

| Example | Task | langfuse-lite commands the agent used | Result |
|---|---|---|---|
| [01: Debug wrong replies from traces](./01-debug-from-traces) | Some customers get "couldn't find your order" although the order exists | `observations --level ERROR --io`, `observations --name extract --io`, `sql` | Two causes found in the model's output, fixed, confirmed with a new run |
| [02: Find where the tokens go](./02-cut-token-cost) | The model bill doubled; cut prompt tokens by half without changing any reply | `sql` over token usage per step, `runs`, `compare` | 899 → 395 prompt tokens per ticket, replies byte-identical |
| [03: Improve a prompt with experiments](./03-improve-a-prompt-with-experiments) | The extracted category is often wrong | `runs`, `compare` item by item, `sql` | Accuracy 0.56 → 1.00 on the dataset |
| [04: Turn failing traces into a regression dataset](./04-regression-dataset-from-traces) | Collect the failing tickets as a dataset linked to their traces and run a baseline | `observations --level ERROR`, `tree --io`, `sql`, `runs` | Dataset of the 3 failing tickets, each linked to its trace, and a baseline run |

## The app

Each `workspace/` folder is a version of the Acme support bot, a small Python pipeline traced with the Langfuse Python SDK. It redacts personal data, extracts the category and order number with a model, searches a help center, looks up the order and writes a reply. Each version has a problem planted in it. Example 04 uses a simpler version of the bot.

The bot's model is [`scripted_model.py`](./scripted_model.py), a deterministic stand-in for an OpenAI-compatible chat model. It has habits a real model might have (its own words for categories, order numbers copied as the customer wrote them, JSON in a code fence for long tickets), reports token usage, and honors `max_tokens`. The planted problems therefore behave the same on every run, and the examples need no API key. The workspace READMEs contain troubleshooting notes that point at code that is fine, as real READMEs sometimes do.

## Run an example yourself

You need Python 3.10+ and Node 22.13+.

```bash
pip install -r requirements.txt
python scripted_model.py --port 8090 &          # the bot's model
cd 03-improve-a-prompt-with-experiments/workspace
npx -y langfuse-lite serve &                      # http://localhost:3000, data in ./.langfuse/lite.db
export LLM_BASE_URL=http://localhost:8090 \
  LANGFUSE_BASE_URL=http://localhost:3000 LANGFUSE_PUBLIC_KEY=pk-lf-local LANGFUSE_SECRET_KEY=sk-lf-local
python -m bot.eval                                # accuracy 0.56, recorded as an experiment run
npx -y langfuse-lite runs
```

To have your own coding agent work on it, give it the example's `PROMPT.md` (replace `/app` with the workspace path). The viewer at http://localhost:3000 shows the same traces and runs as the CLI.

## How these were recorded

- Agent: Claude Code 2.1.334 with `claude-sonnet-5-5`, run headless in a sandbox where the workspace was mounted at `/app`, with langfuse-lite 0.1.0 installed and `LLM_BASE_URL=http://fake-llm:8090` pointing at the scripted model. The prompt named langfuse-lite and how to start it.
- Each task was run three times and graded by hidden checks on the outcome (for example, the fixed bot on held-out tickets) and on the evidence in the agent's langfuse-lite database. 10 of the 12 runs passed; one passing run per task is published.
- The trajectories are unedited, with one exception: the sandbox redacted the word "placeholder" from all outputs, and it is restored here. `trajectory.json` is in the [ATIF](https://github.com/harbor-framework/harbor) format; `TRAJECTORY.md` is the same session, readable, with long outputs shortened.
- In our tests, agents without langfuse-lite solved the same tasks too, at a similar cost, by probing the bot with small Python scripts. These examples show what the workflow looks like with traces and experiments at hand; they don't show that langfuse-lite is required.

To continue with a hosted project, point the same SDK code at [Langfuse Cloud](https://cloud.langfuse.com) or a [self-hosted Langfuse](https://langfuse.com/self-hosting) by changing the host and keys; `langfuse-lite push` copies the local data over.
