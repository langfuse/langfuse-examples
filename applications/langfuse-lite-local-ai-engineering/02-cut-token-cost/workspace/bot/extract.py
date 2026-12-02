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
# Words the model uses for some categories.
SYNONYMS = {"returns": "refund", "return": "refund", "payments": "billing", "payment": "billing",
            "delivery": "shipping", "login": "account"}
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
    label = SYNONYMS.get(label, label)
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
