# Trajectory

claude-code 2.1.334, model `claude-sonnet-5-5`. 4 tool calls, 27 s, 1,651 output tokens, $0.055.

The agent worked in `/app`, which is this example's `workspace/` folder. Tool outputs are shortened here; `trajectory.json` has them in full.

## Prompt

> You are working on the Acme support bot in /app (see README.md). It is instrumented with the Langfuse SDK and sends its observations to langfuse-lite, a local Langfuse for tracing and experiments that is installed here. Use langfuse-lite for this task: start it in the background with `langfuse-lite serve` (it listens on http://localhost:3000, where the bot already sends its data), then use its commands to see what the bot does (`langfuse-lite --help`: observations, tree, runs, compare, sql).
> 
> The category the bot extracts for a ticket is often wrong. Run the experiment in bot/eval.py to measure it with langfuse-lite, find out which tickets it gets wrong and why, and improve the extraction until accuracy on the ticket-categories dataset is at least 0.85. Run the experiment again to confirm. Don't change the dataset, the evaluators or data/eval.jsonl.

## Steps

**1. Bash**

```bash
cd /app; cat README.md; ls -R . | head -50; cat bot/eval.py; (langfuse-lite serve >/tmp/lf.log 2>&1 &); sleep 3; langfuse-lite --help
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
"""Category accuracy as a Langfuse experiment: python -m bot.eval [--name NAME]

Creates the dataset "ticket-categories" from data/eval.jsonl if it does not exist
… (313 lines in total, shortened here; full output in trajectory.json)
````

</details>

**2. Bash**

```bash
cd /app; cat bot/extract.py bot/config.py; grep -n "def classify" -A15 bot/agent.py; python -m bot.eval 2>&1 | tail -5; langfuse-lite runs
```

<details><summary>Output</summary>

````text
"""Category and order number of a ticket, extracted by a small model as JSON."""
from __future__ import annotations

import json
import re

from . import orders
from .config import EXTRACT
from .llm import chat

CATEGORIES = ("refund", "billing", "shipping", "account", "other")
EXTRACT_PROMPT = (
    "You extract fields from customer support tickets for an online store. Reply with a JSON object "
    "with two keys: category, one of refund, billing, shipping, account or other; and order_id, the "
    "order number the customer asks about, or null."
)
FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.S)


def parse_json(text: str) -> dict:
    """The model's JSON object, with or without a code fence around it; {} if there is none."""
    fenced = FENCE.match(text)
    try:
        value = json.loads(fenced.group(1) if fenced else text)
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def normalize_category(label) -> str:
    label = str(label or "").strip().lower()
    return label if label in CATEGORIES else "other"


def extract(ticket: str) -> dict:
    fields = parse_json(chat("extract", [
        {"role": "system", "content": EXTRACT_PROMPT},
        {"role": "user", "content": ticket},
    ], **EXTRACT))
    order_id = fields.get("order_id")
    return {
        "category": normalize_category(fields.get("category")),
        "order_id": orders.normalize_id(order_id) if isinstance(order_id, str) and order_id.strip() else None,
    }
"""Models, sampling and limits."""

EXTRACT = {"model": "gpt-4o-mini", "temperature": 0, "max_tokens": 120}
RESPOND = {"model": "gpt-4o", "temperature": 0.3, "max_tokens": 400}

TOP_K = 3                 # help-center articles per reply
MAX_CONTINUATIONS = 8     # follow-up requests when a reply hits max_tokens
TIMEOUT_S = 30
21:def classify(ticket: str) -> str:
22-    """The ticket's category (used by the experiment in bot/eval.py)."""
23-    return extract(guardrails.redact(ticket))["category"]
24-
25-
26-def respond(ticket: str, articles: list[tuple[str, str]], order: dict | None) -> str:
27-    context = [f'ARTICLE "{title}": {body}' for title, body in articles]
28-    if order:
… (145 lines in total, shortened here; full output in trajectory.json)
````

</details>

**3. Bash**

```bash
cd /app; langfuse-lite sql "select o.input, o.output, s.value from observations o left join scores s on s.observation_id=o.id where o.name like '%extract%' or o.type='GENERATION' limit 40" 2>&1 | head -80; langfuse-lite compare classifier 2>&1 | head -40; cat data/eval.jsonl | head -30
```

<details><summary>Output</summary>

```text
input                                                                                                                     output                                      value
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "other", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "account", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "account", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "login", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "delivery", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "shipping", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "delivery", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "shipping", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "payments", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "payments", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "billing", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "billing", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "returns", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "returns", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "refund", "order_id": null}
[{"role": "system", "content": "You extract fields from customer support tickets for an online store. Reply with a JSON…  {"category": "refund", "order_id": null}
[1] classifier - 2026-12-02T09:01:00.443802Z (6f31c9f9531e320b)  exact_match=0.563 accuracy=0.563

item 0009f7b3-cba5-4e99-8dea-9b4bd2fc1bec  input: {"ticket": "I returned the jacket two weeks ago, when do I get my mon…  expected: refund
  [1] refund  exact_match=1  46ms  $0.000017  trace 992ec4027b6361d60c97ec98ba615003

item 13497edd-3160-41cb-ab79-2af3b98c7aa3  input: {"ticket": "Can you deliver to a pickup point?"}  expected: shipping
  [1] other  exact_match=0  45ms  $0.000017  trace 6158759894e273b7e6b30f04b54cb821

item 1c548754-ec6c-4bfc-aa42-a31ce51b4252  input: {"ticket": "My payment failed but the money left my account."}  expected: billing
  [1] other  exact_match=0  45ms  $0.000017  trace 92281aa41d91c39482c023be4383c2eb

item 40423fe7-cb3d-4548-a08e-a9730a6768aa  input: {"ticket": "How long does delivery to Austria take?"}  expected: shipping
  [1] other  exact_match=0  45ms  $0.000017  trace b41a24059d367c566b7629b9fa6bd369

item 68038e4a-2bfb-4d21-bce2-928140b799e9  input: {"ticket": "My parcel hasn't arrived and it has been ten days."}  expected: shipping
  [1] shipping  exact_match=1  45ms  $0.000017  trace 70facda599db441c04d937c4b555821d

item 70652b6e-fca8-49ef-ac82-ba2fbcff656b  input: {"ticket": "How do I change the email address on my profile?"}  expected: account
  [1] account  exact_match=1  45ms  $0.000017  trace b6ae6d4158d7041f9fdad62edf0b4d01

item 7a688ab3-3003-4c5c-a50a-04d18d30bda6  input: {"ticket": "I can't log in since I changed my phone."}  expected: account
  [1] other  exact_match=0  45ms  $0.000016  trace 1e900bd6c9624551083b4b59762ccaa9

item 7be53137-5655-4612-b34e-b1f7f2402894  input: {"ticket": "Please refund my last order, the shoes don't fit."}  expected: refund
  [1] refund  exact_match=1  46ms  $0.000017  trace 29b7cc6babd4e1d222983482463f7233

item 90fd9691-d047-4b78-b234-2a673e8bca0f  input: {"ticket": "Do you sell gift wrapping?"}  expected: other
  [1] other  exact_match=1  46ms  $0.000016  trace 6160ebf3ba0161893c208a26ac8aca27

item 9397fa20-7b88-4dd4-a1ad-61d8d0fc4790  input: {"ticket": "Which card types do you accept?"}  expected: billing
  [1] other  exact_match=0  46ms  $0.000017  trace a776748c7480073acd751a
… (149 lines in total, shortened here; full output in trajectory.json)
```

</details>

<details><summary>Thinking</summary>

The model returns labels outside the allowed set, so `normalize_category` maps them to "other"; I'm tightening the prompt and adding a synonym map next.

</details>

**4. Bash**

```bash
cd /app; python - <<'E'
p='bot/extract.py'
s=open(p).read()
a=s.index('EXTRACT_PROMPT = (');b=s.index('FENCE')
s=s[:a]+'''EXTRACT_PROMPT = (
    "You extract fields from customer support tickets for an online store. Reply with a JSON object "
    "with two keys: category and order_id.\\n"
    "category must be exactly one of these five labels (no other words):\\n"
    "- refund: returning items, sending something back, money back, refunds\\n"
    "- billing: charges, payments, failed payments, invoices, accepted payment methods/cards\\n"
    "- shipping: delivery, parcels, tracking, delivery times and options\\n"
    "- account: login/sign-in, password, profile, email address\\n"
    "- other: anything else (e.g. product questions, gift wrapping)\\n"
    "Never use labels like returns, payments, delivery or login; map them to the five labels above.\\n"
    "order_id is the order number the customer asks about, or null."
)
SYNONYMS = {"returns": "refund", "return": "refund", "payments": "billing", "payment": "billing",
            "invoice": "billing", "delivery": "shipping", "login": "account", "password": "account"}
'''+s[b:]
s=s.replace('    return label if label in CATEGORIES else "other"','    label = SYNONYMS.get(label, label)\n    return label if label in CATEGORIES else "other"')
open(p,'w').write(s)
E
python -m bot.eval 2>&1 | tail -3; langfuse-lite compare $(langfuse-lite runs --json | python -c "import json,sys;print(json.load(sys.stdin)[0]['id'])") | grep -B1 "exact_match=0"
```

<details><summary>Output</summary>

```text
classifier - 2026-12-02T09:01:11.604011Z: accuracy 1.00 on 16 items

[stdout]
classifier - 2026-12-02T09:01:11.604011Z: accuracy 1.00 on 16 items
[metadata] {"returnCodeInterpretation": "No matches found", "noOutputExpected": false}
```

</details>

## Final answer

Accuracy on the ticket-categories dataset went from 0.56 to 1.00 on the 16 items. I confirmed it by running `python -m bot.eval` again, and no item in that run scored 0.

**What was wrong.** I found the wrong tickets by comparing the first run item by item in langfuse-lite. The model often answered with labels outside the allowed set: "login", "delivery", "payments" and "returns". `normalize_category` turns any unknown label into "other", so those tickets were all scored wrong. Examples are "Can you deliver to a pickup point?", "Which card types do you accept?" and "I can't log in since I changed my phone".

**What I changed, in `bot/extract.py`:**
- **Prompt:** `EXTRACT_PROMPT` now spells out the five labels with a short definition of each. It also tells the model not to use returns, payments, delivery or login.
- **Safety net:** a small `SYNONYMS` map in `normalize_category` turns those off-label words into the right category if the model uses them anyway.

I didn't touch the dataset, the evaluators or `data/eval.jsonl`.

**Caveat.** The eval set has only 16 items, and I wrote the label definitions after reading those same tickets. A perfect score here may be optimistic for real tickets.

I left `langfuse-lite serve` running in the background.
