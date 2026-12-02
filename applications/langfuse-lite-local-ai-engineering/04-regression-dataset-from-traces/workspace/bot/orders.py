"""Order lookup in data/orders.json."""
from __future__ import annotations

import json
import re
from pathlib import Path

ORDERS = json.loads((Path(__file__).resolve().parent.parent / "data" / "orders.json").read_text())
ORDER_ID = re.compile(r"\b([A-Z]-\d{4})\b")


def find_order_id(ticket: str) -> str:
    match = ORDER_ID.search(ticket)
    if not match:
        raise ValueError("no order number in the ticket")
    return match.group(1)


def lookup(order_id: str) -> dict:
    if order_id not in ORDERS:
        raise KeyError(f"unknown order {order_id}")
    return {"id": order_id, **ORDERS[order_id]}
