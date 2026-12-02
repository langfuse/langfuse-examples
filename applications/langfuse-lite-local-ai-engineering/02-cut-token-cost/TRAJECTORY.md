# Trajectory

claude-code 2.1.334, model `claude-sonnet-5-5`. 7 tool calls, 43 s, 2,814 output tokens, $0.117.

The agent worked in `/app`, which is this example's `workspace/` folder. Tool outputs are shortened here; `trajectory.json` has them in full.

## Prompt

> You are working on the Acme support bot in /app (see README.md). It is instrumented with the Langfuse SDK and sends its observations to langfuse-lite, a local Langfuse for tracing and experiments that is installed here. Use langfuse-lite for this task: start it in the background with `langfuse-lite serve` (it listens on http://localhost:3000, where the bot already sends its data), then use its commands to see what the bot does (`langfuse-lite --help`: observations, tree, runs, compare, sql).
> 
> The bot's model bill has more than doubled since the last release. Use langfuse-lite to find out where the tokens go, then cut the prompt tokens per ticket by at least half without changing any reply customers get: replies must stay word for word the same. Run data/tickets.jsonl before and after the change and compare the two in langfuse-lite.

## Steps

**1. Bash**

```bash
cd /app; cat README.md; ls -R . | head -50; (langfuse-lite serve >/tmp/lf.log 2>&1 &); sleep 2; langfuse-lite --help
```

<details><summary>Output</summary>

````text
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
.:
README.md
bot
data

./bot:
__init__.py
agent.py
config.py
eval.py
extract.py
guardrails.py
kb.py
llm.py
orders.py
run.py

./data:
eval.jsonl
orders.json
tickets.jsonl
langfuse-lite 0.1.0 (Langfuse 4.83.0 data model)

A local Langfuse for experiment runs and agent tracing: one process, one SQLite
… (195 lines in total, shortened here; full output in trajectory.json)
````

</details>

**2. Bash**

```bash
cd /app; cat bot/agent.py bot/config.py bot/extract.py bot/llm.py bot/kb.py bot/run.py; wc -l data/*; env | grep -E "LLM|LANGFUSE"
```

<details><summary>Output</summary>

```text
"""The support pipeline: redact, extract, retrieve, look up the order, respond."""
from __future__ import annotations

import json

from langfuse import get_client

from . import guardrails, kb, orders
from .config import RESPOND, TOP_K
from .extract import extract
from .llm import chat

RESPOND_PROMPT = (
    "You are Acme's support assistant. Answer the customer in one or two sentences, using only the "
    "context below the ticket. Be friendly and concrete, and never promise anything the context does "
    "not say. If the context has an order record, answer with its status. After the answer, list the "
    "titles of the articles in the context."
)


def classify(ticket: str) -> str:
    """The ticket's category (used by the experiment in bot/eval.py)."""
    return extract(guardrails.redact(ticket))["category"]


def respond(ticket: str, articles: list[tuple[str, str]], order: dict | None) -> str:
    context = [f'ARTICLE "{title}": {body}' for title, body in articles]
    if order:
        context.insert(0, "ORDER " + json.dumps(order))
    user = ticket + "\n\nCONTEXT\n" + "\n".join(context)
    return chat("respond", [
        {"role": "system", "content": RESPOND_PROMPT},
        {"role": "user", "content": user},
    ], **RESPOND)


def handle(ticket: str) -> dict:
    """Answers one ticket; returns the category, the order number, the reply and the order record."""
    langfuse = get_client()
    with langfuse.start_as_current_observation(name="support-bot", as_type="agent", input={"ticket": ticket}) as root:
        clean = guardrails.redact(ticket)
        fields = extract(clean)
        with langfuse.start_as_current_observation(name="search_help_center", as_type="retriever",
                                                     input={"query": clean, "top_k": TOP_K}) as retrieval:
            articles = kb.search(clean, top_k=TOP_K)
            retrieval.update(output=[title for title, _ in articles])
        order = None
        if fields["order_id"]:
            with langfuse.start_as_current_observation(name="lookup_order", as_type="tool",
                                                         input={"order_id": fields["order_id"]}) as tool:
                try:
                    order = orders.lookup(fields["order_id"])
                    tool.update(output=order)
                except KeyError as exc:
                    tool.update(level="ERROR", status_message=str(exc))
        reply = respond(clean, articles, order)
        result = {**fields, "reply": reply, "order": order}
        root.update(output=result)
        return result
"""Models, sampling and limits."""
… (527 lines in total, shortened here; full output in trajectory.json)
```

</details>

**3. Bash**

```bash
cd /app; python -m bot.run --tickets data/tickets.jsonl > /tmp/before.jsonl 2>/tmp/err; tail -3 /tmp/err; wc -l /tmp/before.jsonl; langfuse-lite sql "select name, count(*), sum(input_usage), sum(output_usage) from observations where type='GENERATION' group by name"; langfuse-lite observations --limit 3
```

<details><summary>Output</summary>

```text
16 /tmp/before.jsonl
name     count(*)  sum(input_usage)  sum(output_usage)
extract  16        1254              187
respond  40        13130             526
trace_id                          name         type   start                duration  obs  errors  tokens  cost     experiment
6751fbaad93e499eecfaf795fdefcc76  support-bot  AGENT  2026-12-02 09:00:55  282ms     7            1515    $0.0040
2de53e0bc3090a972ca026f0b9414608  support-bot  AGENT  2026-12-02 09:00:55  339ms     8            1813    $0.0049
617c0fbbe45bc8ad1e1ca5a5ae0a3d63  support-bot  AGENT  2026-12-02 09:00:54  224ms     6            1190    $0.0031

3 root observations. Drill into one: langfuse-lite tree <trace_id>

[stdout]
16 /tmp/before.jsonl
name     count(*)  sum(input_usage)  sum(output_usage)
extract  16        1254              187
respond  40        13130             526
trace_id                          name         type   start                duration  obs  errors  tokens  cost     experiment
6751fbaad93e499eecfaf795fdefcc76  support-bot  AGENT  2026-12-02 09:00:55  282ms     7            1515    $0.0040
2de53e0bc3090a972ca026f0b9414608  support-bot  AGENT  2026-12-02 09:00:55  339ms     8            1813    $0.0049
617c0fbbe45bc8ad1e1ca5a5ae0a3d63  support-bot  AGENT  2026-12-02 09:00:54  224ms     6            1190    $0.0031

3 root observations. Drill into one: langfuse-lite tree <trace_id>
[metadata] {"noOutputExpected": false}
```

</details>

**4. Bash**

```bash
cd /app; sed -i 's/"max_tokens": 16}  # keep.*/"max_tokens": 256}  # high enough that replies are never cut off (each continuation resends the whole prompt)/' bot/config.py; python -m bot.run --tickets data/tickets.jsonl > /tmp/after.jsonl; cmp /tmp/before.jsonl /tmp/after.jsonl && echo SAME; langfuse-lite sql "select name, count(*), sum(input_usage), sum(output_usage) from observations where type='GENERATION' group by name"; langfuse-lite runs; langfuse-lite sql "select name,count(*) from observations where name='support-bot'"
```

<details><summary>Output</summary>

```text
SAME
name     count(*)  sum(input_usage)  sum(output_usage)
extract  32        2508              374
respond  56        18192             1052
No experiment runs yet. Run one with the SDK's run_experiment.
name         count(*)
support-bot  32

[stdout]
SAME
name     count(*)  sum(input_usage)  sum(output_usage)
extract  32        2508              374
respond  56        18192             1052
No experiment runs yet. Run one with the SDK's run_experiment.
name         count(*)
support-bot  32
[metadata] {"noOutputExpected": false}
```

</details>

**5. Bash**

```bash
cd /app; cat bot/eval.py; head -2 data/eval.jsonl
```

<details><summary>Output</summary>

```text
"""Category accuracy as a Langfuse experiment: python -m bot.eval [--name NAME]

Creates the dataset "ticket-categories" from data/eval.jsonl if it does not exist
yet, runs the category extraction on every item and scores exact_match per item and
accuracy for the run.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from langfuse import Evaluation, get_client

from .agent import classify

DATASET = "ticket-categories"
DATA = Path(__file__).resolve().parent.parent / "data" / "eval.jsonl"


def ensure_dataset():
    langfuse = get_client()
    try:
        return langfuse.get_dataset(DATASET)
    except Exception:
        langfuse.create_dataset(name=DATASET, description="Support tickets with their correct category")
        for line in DATA.read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                langfuse.create_dataset_item(dataset_name=DATASET, input={"ticket": row["ticket"]},
                                             expected_output=row["category"])
        return langfuse.get_dataset(DATASET)


def exact_match(*, output, expected_output, **_):
    return Evaluation(name="exact_match", value=1.0 if output == expected_output else 0.0)


def accuracy(*, item_results, **_):
    values = [e.value for r in item_results for e in r.evaluations if e.name == "exact_match"]
    return Evaluation(name="accuracy", value=sum(values) / len(values) if values else 0.0)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--name", default="classifier", help="experiment name")
    args = p.parse_args()
    dataset = ensure_dataset()
    result = dataset.run_experiment(
        name=args.name, task=lambda *, item, **_: classify(item.input["ticket"]),
        evaluators=[exact_match], run_evaluators=[accuracy], max_concurrency=4,
    )
    score = next((e.value for e in result.run_evaluations if e.name == "accuracy"), None)
    print(f"{result.run_name}: accuracy {score:.2f} on {len(result.item_results)} items")
    get_client().flush()


if __name__ == "__main__":
    main()
{"ticket": "Please refund my last order, the shoes don't fit.", "category": "refund"}
… (125 lines in total, shortened here; full output in trajectory.json)
```

</details>

<details><summary>Thinking</summary>

The respond step's max_tokens=16 cuts off most replies, so bot/llm.py re-sends the prompt 40 times for 16 tickets. Raising it to 256 stops the continuations with identical replies, and I'm recording both settings as experiment runs for the side-by-side comparison next.

</details>

**6. Bash**

```bash
mkdir -p /tmp/scripts; cat > /tmp/scripts/cmp.py <<'EOF'
import sys, json
sys.path.insert(0, "/app")
from langfuse import get_client, Evaluation
from bot import agent, config
lf = get_client()
D = "tickets-before-after"
try: ds = lf.get_dataset(D)
except Exception:
    lf.create_dataset(name=D)
    for l in open("/app/data/tickets.jsonl"):
        if l.strip(): lf.create_dataset_item(dataset_name=D, input={"ticket": json.loads(l)["ticket"]})
    ds = lf.get_dataset(D)
name, mt = sys.argv[1], int(sys.argv[2])
agent.RESPOND["max_tokens"] = mt
ds.run_experiment(name=name, task=lambda *, item, **_: agent.handle(item.input["ticket"])["reply"], max_concurrency=1)
lf.flush()
EOF
cd /tmp/scripts; python cmp.py before 16 >/dev/null; python cmp.py after 256 >/dev/null; cd /app; langfuse-lite runs; langfuse-lite compare before after | head -30
langfuse-lite sql "select experiment_run_name, count(*), sum(input_usage) from observations where type='GENERATION' group by 1" 2>&1 | head
```

<details><summary>Output</summary>

```text
id                name                                  dataset               items  errors  avg latency  cost     scores
68748026b1847771  after - 2026-12-02T09:01:14.663015Z   tickets-before-after  16             103ms        $0.0182
443d2d1d43b871e2  before - 2026-12-02T09:01:11.285969Z  tickets-before-after  16             192ms        $0.0384
[1] before - 2026-12-02T09:01:11.285969Z (443d2d1d43b871e2)  
[2] after - 2026-12-02T09:01:14.663015Z (68748026b1847771)  

item 1f3f818a-8411-4f98-9e10-4423aeb5b746  input: {"ticket": "My card ending 4242 was declined but the order went throu…  expected: null
  [1] Sorry, I couldn't find your order. Could you send me the or…    161ms  $0.0018  trace be649cfb1ad41744a7ee11cfc7e3d0e8
  [2] Sorry, I couldn't find your order. Could you send me the or…    102ms  $0.00097  trace 6b3f0015c867f8288cdcfb0f4573d56d

item 1fabe4d0-1ac8-4831-af85-2f95d675e8c4  input: {"ticket": "Hello, I am writing about order B-2001. The tracking page…  expected: null
  [1] Your order B-2001 is shipped (ETA May 12).    106ms  $0.0010  trace f9c1e0a6417d64ec24fc08ab9e703ca7
  [2] Your order B-2001 is shipped (ETA May 12).    106ms  $0.0010  trace 97b8fe255e2e04152e638d7d972dcee5

item 2f2ecaa0-2543-4ab4-8966-dbd3c1529892  input: {"ticket": "How do I add our VAT number to the invoice?"}  expected: null
  [1] Invoices are emailed after each payment and can be download…    210ms  $0.0024  trace 71205952fd560461dfcc96e220d31e9a
  [2] Invoices are emailed after each payment and can be download…    99ms  $0.0010  trace b28094d73810a1847c09f73a8f7b5872

item 3882c208-60da-4c09-b864-923cff8c369a  input: {"ticket": "I want a refund for order a-1077, the blender stopped wor…  expected: null
  [1] Your order A-1077 is delivered.    105ms  $0.00097  trace 3980332bd9e20d17e00b8b4da18bbd01
  [2] Your order A-1077 is delivered.    105ms  $0.00097  trace 861733ce446a98e90f37924b18370396

item 48993471-4bbf-491b-9636-fca2518fa146  input: {"ticket": "Where is my order A-1042? It was supposed to arrive yeste…  expected: null
  [1] Your order A-1042 is shipped (ETA May 14).    103ms  $0.00093  trace 470ff1e1cac17c49a21adce1ba6a4fa9
  [2] Your order A-1042 is shipped (ETA May 14).    102ms  $0.00093  trace 1e148b5c371db59434b0fd936a4f1132

item 5faf0847-6b49-4fb1-96a4-30a4e5884274  input: {"ticket": "Can I get a refund on a digital download I never opened?"}  expected: null
  [1] Refunds go back to the original payment method within 5 bus…    286ms  $0.0042  trace e0df9b3c23b02a30b2a2747c73ab673d
  [2] Refunds go back to the original payment method within 5 bus…    104ms  $0.0014  trace 4c425c486cdcc0df986a5b4b1f5db6a0

item 6e5a714c-fb14-4ccb-b31e-2ede2de11066  input: {"ticket": "Has my package B2017 shipped yet? The tracking page shows…  expected: null
  [1] Your order B-2017 is delayed at customs (ETA May 20).    104ms  $0.0010  trace 52208893ba607e994b391447d8c4029e
  [2] Your order B-2017 is delayed at customs (ETA May 20).    105ms  $0.0010  trace 80de28a5291690a2f1c8c654216b516d
langfuse-lite: no such column: experiment_run_name
  tables: dataset_items, datasets, observations, otlp_deliveries, otlp_requests, scores
  columns of one: langfuse-lite sql "PRAGMA table_info(observations)"

[stdout]
id                name                                  dataset               items  errors  avg latency  cost     scores
68748026b1847771  after - 2026-12-02T09:01:14.663015Z   tickets-before-after  16             103ms        $0.0182
443d2d1d43b871e2  before - 2026-12-02T09:01:11.285969Z  tickets-before-after  16             192ms        $0.0384
[1] before - 2026-12-02T09:01:11.285969Z (443d2d1d43b871e2)  
[2] after - 2026-12-02T09:01:14.663015Z (68748026b1847771)  

item 1f3f818a-8411-4f98-9e10-4423aeb5b746  input: {"ticket": "My card ending 4242 was declined but the order went throu…  expected: null
  [1] Sorry, I couldn't find your order. Could you send me the or…    161ms  $0.0018  trace be649cfb1ad41744a7ee11cfc7e3d0e8
  [2] Sorry, I couldn't find your order. Could you send me the or…    102ms  $0.00097  trace 6b3f0015c867f8288cdcfb0f4573d56d

item 1fabe4d0-1ac8-4831-af85-2f95d675e8c4  input: {"ticket": "Hello, I am writing about order B-2001. The tracking page…  expected: null
  [1] Your order B-2001 is shipped (ETA May 12).    106ms  $0.0010  trace f9c1e0a6417d64ec24fc08ab9e703ca7
  [2] Your order B-2001 is shipped (ETA May 12).    106ms  $0.0010  trace 97b8fe255e2e04152e638d7d972dcee5

item 2f2ecaa0-2543-4ab4-8966-dbd3c1529892  input: {"ticket": "How do I add our VAT number to the invoice?"}  expected: null
  [1] Invoices are emailed after each payment and can be download…    210ms  $0.0024  trace 71205952fd560461dfcc96e220d31e9a
  [2] Invoices are emailed after each payment and can be download…    99ms  $0.0010  trace b28094d73810a1847c09f73a8f7b5872

item 3882c208-60da-4c09-b864-923cff8c369a  input: {"ticket": "I want a refund for order a-1077, the blender stopped wor…  expected: null
  [1] Your order A-
… (75 lines in total, shortened here; full output in trajectory.json)
```

</details>

**7. Bash**

```bash
cd /app; langfuse-lite sql "select substr(experiment_name,1,8) r, count(*) n, sum(input_usage) p from observations where type='GENERATION' and experiment_name is not null group by 1" 2>&1|head; langfuse-lite compare before after --json | python3 -c "
import sys,json;d=json.load(sys.stdin);print(str(d)[:300])"
```

<details><summary>Output</summary>

```text
r         n   p
after -   32  6316
before -  56  14384
{'runs': [{'id': '443d2d1d43b871e2', 'name': 'before - 2026-12-02T09:01:11.285969Z', 'summary': {}}, {'id': '68748026b1847771', 'name': 'after - 2026-12-02T09:01:14.663015Z', 'summary': {}}], 'items': [{'itemId': '1f3f818a-8411-4f98-9e10-4423aeb5b746', 'input': '{"ticket": "My card ending 4242 was d

[stdout]
r         n   p
after -   32  6316
before -  56  14384
{'runs': [{'id': '443d2d1d43b871e2', 'name': 'before - 2026-12-02T09:01:11.285969Z', 'summary': {}}, {'id': '68748026b1847771', 'name': 'after - 2026-12-02T09:01:14.663015Z', 'summary': {}}], 'items': [{'itemId': '1f3f818a-8411-4f98-9e10-4423aeb5b746', 'input': '{"ticket": "My card ending 4242 was d
[metadata] {"noOutputExpected": false}
```

</details>

## Final answer

Prompt tokens per ticket fell from 899 to 395, a 56% cut, and every reply is word for word the same.

**Where the tokens went.** `RESPOND["max_tokens"]` in `bot/config.py` was 16, with the comment "keep replies short and cheap". Most replies are longer than 16 tokens, so they were cut off. `bot/llm.py` then continued each one with a new request that re-sent the full prompt (system prompt, ticket and help-center articles) plus the partial reply. Sixteen tickets made 40 `respond` calls, and each call carried the whole prompt again.

**The fix.** I changed `max_tokens` to 256 in `bot/config.py` and left everything else alone. The model still writes the same one or two sentences. They now arrive in one call instead of several.

**Results on `data/tickets.jsonl`** (16 tickets, `langfuse-lite compare before after`):

| | before | after |
|---|---|---|
| `respond` calls | 40 | 16 |
| prompt tokens, all calls | 14,384 | 6,316 |
| prompt tokens per ticket | 899 | 395 |
| cost for the run | $0.0384 | $0.0182 |

- **Replies:** the plain `bot.run` outputs from before and after are byte-identical (`cmp` reported no difference). The compare view also shows the same replies for each ticket.
- **Latency:** average latency per item dropped from 192 ms to 103 ms.
- **Runs:** the `before` and `after` runs come from a helper script at `/tmp/scripts/cmp.py`, outside the repo. It runs the tickets through `handle()` with `max_tokens` set to 16 and then 256. That is how `compare` could line the two up item by item.
- **Extra traces:** the `langfuse-lite` database also holds some ungrouped traces from my plain `bot.run` runs. Only the `before` and `after` experiment runs matter for the numbers above.
- **Unexplored:** I didn't try trimming the system prompt or lowering `TOP_K`, since the continuations were the bulk of the waste and the target was already met.
