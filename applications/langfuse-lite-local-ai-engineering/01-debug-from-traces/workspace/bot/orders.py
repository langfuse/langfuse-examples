"""Order lookup in data/orders.json."""
from __future__ import annotations

import json
from pathlib import Path

ORDERS = json.loads((Path(__file__).resolve().parent.parent / "data" / "orders.json").read_text())


def lookup(order_id: str) -> dict:
    if order_id not in ORDERS:
        raise KeyError(f"unknown order {order_id}")
    return {"id": order_id, **ORDERS[order_id]}
