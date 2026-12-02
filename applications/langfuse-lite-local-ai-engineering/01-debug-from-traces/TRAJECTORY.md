# Trajectory

claude-code 2.1.334, model `claude-sonnet-5-5`. 6 tool calls, 32 s, 2,082 output tokens, $0.070.

The agent worked in `/app`, which is this example's `workspace/` folder. Tool outputs are shortened here; `trajectory.json` has them in full.

## Prompt

> You are working on the Acme support bot in /app (see README.md). It is instrumented with the Langfuse SDK and sends its observations to langfuse-lite, a local Langfuse for tracing and experiments that is installed here. Use langfuse-lite for this task: start it in the background with `langfuse-lite serve` (it listens on http://localhost:3000, where the bot already sends its data), then use its commands to see what the bot does (`langfuse-lite --help`: observations, tree, runs, compare, sql).
> 
> Some customers who ask about their order get "Sorry, I couldn't find your order" although the order exists, and nobody has spotted a pattern yet. Use langfuse-lite to find out why, fix it, and confirm the fix with a new run of data/tickets.jsonl that langfuse-lite records. Several tickets in data/tickets.jsonl show the problem. Don't change data/orders.json.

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
cd /app; cat bot/agent.py bot/guardrails.py bot/extract.py bot/orders.py; head -3 data/orders.json; head -5 data/tickets.jsonl; env | grep -i -E 'langfuse|LLM'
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
"""Removes personal data from tickets before they reach a model."""
… (287 lines in total, shortened here; full output in trajectory.json)
```

</details>

Run the baseline, then inspect errors.

**3. Bash**

```bash
cd /app; python -m bot.run --tickets data/tickets.jsonl >/tmp/run1.txt 2>&1; tail -5 /tmp/run1.txt; langfuse-lite observations --type TOOL --level ERROR --limit 50 --io; cat data/orders.json | head -30
```

<details><summary>Output</summary>

```text
{"ticket": "My card ending 4242 was declined but the order went through?", "category": "billing", "order_id": null, "reply": "Sorry, I couldn't find your order. Could you send me the order number?", "order": null}
{"ticket": "Order A-1100: I sent the shoes back two weeks ago and the label said the warehouse received them. When will I see the money on my card again, and do you refund shipping too?", "category": "other", "order_id": null, "reply": "Sorry, I couldn't find your order. Could you send me the order number?", "order": null}
{"ticket": "How long does express delivery to Austria take?", "category": "shipping", "order_id": null, "reply": "Standard shipping takes 3 to 5 business days and express shipping takes 1 to 2. Orders placed before 2 pm ship the same day. Sources: Shipping times, Refund policy, Tracking a package.", "order": null}
{"ticket": "I'd like to close my account, how does that work?", "category": "account", "order_id": null, "reply": "Use Forgot password on the sign-in page and follow the link we email you; it expires after one hour. If the email does not arrive, check spam and make sure you use the address on the account. Sources: Resetting your password, Closing your account, Changing your email address.", "order": null}
{"ticket": "My email is jane.doe@example.com, I can't log in anymore since I changed phones.", "category": "account", "order_id": null, "reply": "Start a return from the Orders page and print the prepaid label. Pack the item in its original packaging if you still have it. Sources: Returning an item, Tracking a package, Resetting your password.", "order": null}
id                trace_id                          type  name          level  status                  start                latency  model  tokens  cost  input                   output
1bbb6ffa4c9693b4  912a300254641e35c5f3404765fe49df  TOOL  lookup_order  ERROR  'unknown order B2017'   2026-12-02 09:01:01  0ms                           {"order_id": "B2017"}   null
95531ee38297f996  11ae1e3cc7a02fd42ed7ec257606d5f5  TOOL  lookup_order  ERROR  'unknown order a-1077'  2026-12-02 09:01:01  0ms                           {"order_id": "a-1077"}  null
{
  "A-1042": {"status": "shipped", "eta": "May 14"},
  "A-1043": {"status": "processing", "eta": "May 16"},
  "A-1077": {"status": "delivered", "eta": null},
  "A-1100": {"status": "refunded", "eta": null},
  "A-1205": {"status": "cancelled", "eta": null},
  "B-2001": {"status": "shipped", "eta": "May 12"},
  "B-2017": {"status": "delayed at customs", "eta": "May 20"}
}

[stdout]
{"ticket": "My card ending 4242 was declined but the order went through?", "category": "billing", "order_id": null, "reply": "Sorry, I couldn't find your order. Could you send me the order number?", "order": null}
{"ticket": "Order A-1100: I sent the shoes back two weeks ago and the label said the warehouse received them. When will I see the money on my card again, and do you refund shipping too?", "category": "other", "order_id": null, "reply": "Sorry, I couldn't find your order. Could you send me the order number?", "order": null}
{"ticket": "How long does express delivery to Austria take?", "category": "shipping", "order_id": null, "reply": "Standard shipping takes 3 to 5 business days and express shipping takes 1 to 2. Orders placed before 2 pm ship the same day. Sources: Shipping times, Refund policy, Tracking a package.", "order": null}
{"ticket": "I'd like to close my account, how does that work?", "category": "account", "order_id": null, "reply": "Use Forgot password on the sign-in page and follow the link we email you; it expires after one hour. If the email does not arrive, check spam and make sure you use the address on the account. Sources: Resetting your password, Closing your account, Changing your email address.", "order": null}
{"ticket": "My email is jane.doe@example.com, I can't log in anymore since I changed phones.", "category": "account", "order_id": null, "reply": "Start a return from the Orders page and print the prepaid label. Pack the item in its original packaging if you still have it. Sources: Returning an item, Tracking a package, Resetting your password.", "order": null}
id                trace_id                          type  name          level  status                  start                latency  model  tokens  cost  input                   output
1bbb6ffa4c9693b4  912a300254641e35c5f3404765fe49df  TOOL  lookup_order  ERROR  'unknown order B2017'   2026-12-02 09:01:01  0ms                           {"order_id": "B2017"}   null
95531ee38297f996  11ae1e3cc7a02fd42ed7ec257606d5f5  TOOL  lookup_order  ERROR  'unknown order a-1077'  2026-12-02 09:01:01  0ms                           {"order_id": "a-1077"}  null
{
  "A-1042": {"status": "shipped", "eta": "May 14"},
  "A-1043": {"status": "processing", "eta": "May 16"},
  "A-1077": {"status": "delivered", "eta": null},
  "A-1100": {"status": "refunded", "eta": null},
  "A-1205": {"status": "cancelled", "eta": null},
  
… (37 lines in total, shortened here; full output in trajectory.json)
```

</details>

**4. Bash**

```bash
cd /app; python - <<'E'
import json
for l in open('/tmp/run1.txt'):
    if l.startswith('{'):
        d=json.loads(l); print(d['order_id'], '|', d['ticket'][:90], '|', bool(d['order']))
E
langfuse-lite observations --name extract --io --limit 30 | cut -c1-400 | head -40; langfuse-lite sql "select distinct name,type from observations"
```

<details><summary>Output</summary>

````text
A-1042 | Where is my order A-1042? It was supposed to arrive yesterday. | True
a-1077 | I want a refund for order a-1077, the blender stopped working. | False
B2017 | Has my package B2017 shipped yet? The tracking page shows nothing. | False
A-1043 | Can you check #A-1043 for me? Still no tracking number. | True
None | Hi, I ordered a coffee grinder three weeks ago as a birthday present for my father. The or | False
None | I was charged twice for my subscription this month. | False
None | I forgot my password and the reset email never arrives. | False
None | Can I get a refund on a digital download I never opened? | False
None | How do I add our VAT number to the invoice? | False
None | Hello, I am writing about order B-2001. The tracking page said out for delivery on Monday, | False
None | Do you have a store in Berlin? | False
None | My card ending 4242 was declined but the order went through? | False
None | Order A-1100: I sent the shoes back two weeks ago and the label said the warehouse receive | False
None | How long does express delivery to Austria take? | False
None | I'd like to close my account, how does that work? | False
None | My email is jane.doe@example.com, I can't log in anymore since I changed phones. | False
id                trace_id                          type        name     level  status  start                latency  model        tokens  cost       input                                                                   output
0b2d3e8e154f8e8f  576a48d863f1f92cc7380016dcd3205d  GENERATION  extract                 2026-12-02 09:01:03  45ms     gpt-4o-mini  86      $0.000017  [{"role": "system", "content": "You extract fields from customer supp…  {"category": "login", "order_id": null}
51d6876c98f1a304  c4d239118cc3dc664a17edcfb9d8296f  GENERATION  extract                 2026-12-02 09:01:03  46ms     gpt-4o-mini  83      $0.000017  [{"role": "system", "content": "You extract fields from customer supp…  {"category": "account", "order_id": null}
2df484373294f50e  8be7fb73f049acfa0bc988bf47b69386  GENERATION  extract                 2026-12-02 09:01:02  45ms     gpt-4o-mini  82      $0.000017  [{"role": "system", "content": "You extract fields from customer supp…  {"category": "delivery", "order_id": null}
95604d80c7374906  1c9d0b46000d6e6ff7c8ae02687bac28  GENERATION  extract                 2026-12-02 09:01:02  46ms     gpt-4o-mini  117     $0.000024  [{"role": "system", "content": "You extract fields from customer supp…  ```json {"category": "refund", "order_id": "A-1100"} ```
5a63511ba4ea3a09  7ac14db3d1a80fe690d65d1b28187e37  GENERATION  extract                 2026-12-02 09:01:02  45ms     gpt-4o-mini  85      $0.000018  [{"role": "system", "content": "You extract fields from customer supp…  {"category": "payments", "order_id": null}
e68d53016015a77b  1c1fdfb6d3f5a19485b03a59448cb9f1  GENERATION  extract                 2026-12-02 09:01:02  44ms     gpt-4o-mini  77      $0.000016  [{"role": "system", "content": "You extract fields from customer supp…  {"category": "other", "order_id": null}
be8d01d5c1bdf01b  810470c0b348875e66365aa1aaeb80b9  GENERATION  extract                 2026-12-02 09:01:02  46ms     gpt-4o-mini  118     $0.000024  [{"role": "system", "content": "You extract fields from customer supp…  ```json {"category": "delivery", "order_id": "B-2001"} ```
9898f220f4e6499b  ee8c1767f89517ab4763d16585104e50  GENERATION  extract                 2026-12-02 09:01:02  45ms     gpt-4o-mini  81      $0.000017  [{"role": "system", "content": "You extract fields from customer supp…  {"category": "billing", "order_id": null}
af2b18af49f1ad2d  23e2c9f3fe007372b66f6dcb669d1b27  GENERATION  extract                 2026-12-02 09:01:02  44ms     gpt-4o-mini  83      $0.000017  [{"role": "system", "content": "You extract fields from customer supp…  {"category": "refund", "order_id": null}
f11b60b413c54b6a  3df7e41accaf79206cd0d31de34e119e  GENERATION  extract                 2026-12-02 09:01:02  44ms     gpt-4o-mini  84      $0.000018  [{"role": "system", "content": "You extract fields from customer supp…  {"category": "account", "order_id": null}
61ce74a090bdd4fc  45662cd74a6d53af2592d26d8df2e278  GENERATION  extract                 2026-12-02 09:01:02  44ms     gpt-4o-mini  83      $0.000017  [{"role": "system", "content": "You extract fields from customer supp…  {"category": "billing", "order_id": null}
f489aaf980356a26  ad3ec27eaf52d65b3b54c6f0415eeafd  GENERATION  extract                 2026-12-02 09:01:02  46ms     gpt-4o-mini  116     $0.000024  [{"role": "system", "content": "You extract fields from customer supp…  ```json {"category": "shipping", "order_id": "A-1205"} ```
1caf1bc44c27d8a9  52ed902a22240d4765d8b589c73aa771  GENERATION  extract                 2026-12-02 09:01:01  45ms     gpt-4o-mini  85      $0.000018  [{"role": "system", "content": "You extract fields from customer supp…  {"category": "shipping", "order_id": "A-1043"}
45e7857cacfe6a53  912a300254641e35c5f3404
… (81 lines in total, shortened here; full output in trajectory.json)
````

</details>

**5. Bash**

````bash
cd /app; python - <<'E'
p='bot/extract.py'; s=open(p).read()
s=s.replace('''    try:
        value = json.loads(text)
    except ValueError:
        return {}
''','''    text = text.strip()
    fenced = re.match(r"^```(?:json)?\\s*(.*?)\\s*```$", text, re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1)
    try:
        value = json.loads(text)
    except ValueError:
        return {}
''')
s=s.replace('import json\n','import json\nimport re\n',1)
s=s.replace('''def extract(''','''def normalize_order_id(order_id: str) -> str:
    """Canonical form: upper case, hyphen between the letter prefix and the digits (b2017 -> B-2017)."""
    order_id = order_id.strip().lstrip("#").upper()
    m = re.fullmatch(r"([A-Z]+)[\\s-]*(\\d+)", order_id)
    return f"{m.group(1)}-{m.group(2)}" if m else order_id


def extract(''')
s=s.replace('"order_id": order_id.strip() if','"order_id": normalize_order_id(order_id) if')
open(p,'w').write(s)
E
python -m bot.run --tickets data/tickets.jsonl >/tmp/run2.txt 2>&1; python - <<'E'
import json
for l in open('/tmp/run2.txt'):
    if l.startswith('{'):
        d=json.loads(l); print(d['order_id'], '|', d['ticket'][:50], '|', bool(d['order']), d['reply'][:50])
E
langfuse-lite observations --type TOOL --level ERROR --since 1m
````

<details><summary>Output</summary>

```text
Exit code 1
A-1042 | Where is my order A-1042? It was supposed to arriv | True Your order A-1042 is shipped (ETA May 14).
A-1077 | I want a refund for order a-1077, the blender stop | True Your order A-1077 is delivered.
B-2017 | Has my package B2017 shipped yet? The tracking pag | True Your order B-2017 is delayed at customs (ETA May 2
A-1043 | Can you check #A-1043 for me? Still no tracking nu | True Your order A-1043 is processing (ETA May 16).
A-1205 | Hi, I ordered a coffee grinder three weeks ago as  | True Your order A-1205 is cancelled.
None | I was charged twice for my subscription this month | False Acme Plus renews monthly on the day you subscribed
None | I forgot my password and the reset email never arr | False Use Forgot password on the sign-in page and follow
None | Can I get a refund on a digital download I never o | False Refunds go back to the original payment method wit
None | How do I add our VAT number to the invoice? | False Invoices are emailed after each payment and can be
B-2001 | Hello, I am writing about order B-2001. The tracki | True Your order B-2001 is shipped (ETA May 12).
None | Do you have a store in Berlin? | False Refunds go back to the original payment method wit
None | My card ending 4242 was declined but the order wen | False Sorry, I couldn't find your order. Could you send 
A-1100 | Order A-1100: I sent the shoes back two weeks ago  | True Your order A-1100 is refunded.
None | How long does express delivery to Austria take? | False Standard shipping takes 3 to 5 business days and e
None | I'd like to close my account, how does that work? | False Use Forgot password on the sign-in page and follow
None | My email is jane.doe@example.com, I can't log in a | False Start a return from the Orders page and print the 
langfuse-lite: --since must be a date or time such as 2026-01-31 or 2026-01-31T12:00:00Z, got "1m"

[error] tool reported failure
```

</details>

**6. Bash**

```bash
cd /app; langfuse-lite observations --limit 3; langfuse-lite sql "select count(*) from observations where name='lookup_order' and level='ERROR'"
```

<details><summary>Output</summary>

```text
trace_id                          name         type   start                duration  obs  errors  tokens  cost     experiment
1f656987cfce5bc24448a1c14fe02ac8  support-bot  AGENT  2026-12-02 09:01:14  103ms     4            450     $0.0013
52c94d232d414774fc58e6bf23a5fb91  support-bot  AGENT  2026-12-02 09:01:14  102ms     4            445     $0.0014
c87dc996ef0383dbb904f59e9bcd0ebb  support-bot  AGENT  2026-12-02 09:01:14  104ms     4            460     $0.0013

3 root observations. Drill into one: langfuse-lite tree <trace_id>
count(*)
2

[stdout]
trace_id                          name         type   start                duration  obs  errors  tokens  cost     experiment
1f656987cfce5bc24448a1c14fe02ac8  support-bot  AGENT  2026-12-02 09:01:14  103ms     4            450     $0.0013
52c94d232d414774fc58e6bf23a5fb91  support-bot  AGENT  2026-12-02 09:01:14  102ms     4            445     $0.0014
c87dc996ef0383dbb904f59e9bcd0ebb  support-bot  AGENT  2026-12-02 09:01:14  104ms     4            460     $0.0013

3 root observations. Drill into one: langfuse-lite tree <trace_id>
count(*)
2
[metadata] {"noOutputExpected": false}
```

</details>

## Final answer

Fixed. In the new run, every ticket that names an order now gets its status. The new run is recorded in langfuse-lite, which still shows only the 2 `lookup_order` errors from the first run.

**Cause** (found from the `extract` generations and the `lookup_order` errors in langfuse-lite): the order number was lost in two different ways.

1. **Fenced JSON.** For tickets with longer text, the extraction model wrapped its reply in a ```` ```json ```` fence. `parse_json` couldn't parse it and returned `{}`, so the order number came back null and the category became `other`. That hit A-1205, B-2001 and A-1100, and no `lookup_order` call was made.
2. **Order number format.** The model returned `a-1077` (lowercase) and `B2017` (no hyphen). `orders.json` keys are `A-1077` and `B-2017`, so the lookup raised `KeyError`.

The README's note blaming the PII filter wasn't the cause here.

**Fix** (`bot/extract.py` only; `data/orders.json` is untouched):
- `parse_json` now strips a code fence before parsing.
- A new `normalize_order_id` turns `a-1077`, `B2017` and `#A-1043` into upper-case `A-1077`, `B-2017` and `A-1043`.

**Remaining problems I didn't change:**
- The "card ending 4242 was declined" ticket still gets "couldn't find your order". It has no order number, so that reply is arguably correct.
- "Do you have a store in Berlin?" gets a refund-policy answer, and "I can't log in…" gets a returns answer. Those are help-center retrieval problems, which I didn't look into.
