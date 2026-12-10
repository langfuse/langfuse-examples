"""Answer tickets: python -m bot.run "ticket text" | --tickets file.jsonl"""
from __future__ import annotations

import argparse
import json

from langfuse import get_client

from .agent import handle


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ticket", nargs="?", help="one ticket's text")
    p.add_argument("--tickets", help="JSONL file with one {\"ticket\": ...} per line")
    args = p.parse_args()
    tickets = [args.ticket] if args.ticket else []
    if args.tickets:
        with open(args.tickets) as f:
            tickets += [json.loads(line)["ticket"] for line in f if line.strip()]
    if not tickets:
        p.error("pass a ticket or --tickets")
    for ticket in tickets:
        print(json.dumps({"ticket": ticket, **handle(ticket)}))
    get_client().flush()


if __name__ == "__main__":
    main()
