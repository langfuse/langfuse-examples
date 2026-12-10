"""Order lookup in data/orders.json."""
from __future__ import annotations

import json
import re
from pathlib import Path

ORDERS = json.loads((Path(__file__).resolve().parent.parent / "data" / "orders.json").read_text())
ORDER_ID = re.compile(r"#?([A-Za-z])-?(\d{4})")


def normalize_id(raw: str) -> str:
    """Order numbers as customers write them ("a-1077", "B2017", "#A-1043") in the stored form ("A-1077")."""
    match = ORDER_ID.fullmatch(raw.strip())
    return f"{match.group(1).upper()}-{match.group(2)}" if match else raw.strip()


def lookup(order_id: str) -> dict:
    if order_id not in ORDERS:
        raise KeyError(f"unknown order {order_id}")
    return {"id": order_id, **ORDERS[order_id]}
