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
