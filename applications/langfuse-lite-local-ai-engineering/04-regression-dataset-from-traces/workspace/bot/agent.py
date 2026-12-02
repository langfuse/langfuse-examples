"""The support pipeline: classify, retrieve, look up the order, respond."""
from __future__ import annotations

import json

from langfuse import get_client

from . import kb, orders
from .llm import chat

CLASSIFY_MODEL = "gpt-4o-mini"
RESPOND_MODEL = "gpt-4o"
TOP_K = 3
CLASSIFY_PROMPT = (
    "You classify customer support tickets for an online store. "
    "Answer with exactly one label: refund, billing, shipping, account or other."
)
RESPOND_PROMPT = (
    "You are Acme's support assistant. Answer the customer in one or two sentences, "
    "using only the context below the ticket."
)


def classify(ticket: str) -> str:
    label = chat("classify", CLASSIFY_MODEL, [
        {"role": "system", "content": CLASSIFY_PROMPT},
        {"role": "user", "content": ticket},
    ], temperature=0)
    return label.strip().lower()


def respond(ticket: str, articles: list[tuple[str, str]], order: dict | None) -> str:
    context = [f'ARTICLE "{title}": {body}' for title, body in articles]
    if order:
        context.insert(0, "ORDER " + json.dumps(order))
    user = ticket + "\n\nCONTEXT\n" + "\n".join(context)
    return chat("respond", RESPOND_MODEL, [
        {"role": "system", "content": RESPOND_PROMPT},
        {"role": "user", "content": user},
    ], temperature=0.3)


def handle(ticket: str) -> dict:
    """Answers one ticket; returns the category, the reply and the order record if one was found."""
    langfuse = get_client()
    with langfuse.start_as_current_observation(name="support-bot", as_type="agent", input={"ticket": ticket}) as root:
        category = classify(ticket)
        with langfuse.start_as_current_observation(name="search_help_center", as_type="retriever",
                                                     input={"query": ticket, "top_k": TOP_K}) as retrieval:
            articles = kb.search(ticket, top_k=TOP_K)
            retrieval.update(output=[title for title, _ in articles])
        order = None
        if category in ("refund", "shipping"):
            with langfuse.start_as_current_observation(name="lookup_order", as_type="tool",
                                                         input={"ticket": ticket}) as tool:
                try:
                    order = orders.lookup(orders.find_order_id(ticket))
                    tool.update(output=order)
                except (ValueError, KeyError) as exc:
                    tool.update(level="ERROR", status_message=str(exc))
        reply = respond(ticket, articles, order)
        result = {"category": category, "reply": reply, "order": order}
        root.update(output=result)
        return result
