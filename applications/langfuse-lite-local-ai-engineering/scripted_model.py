"""A scripted chat model for the Acme support bot in these examples (OpenAI chat-completions shape).

    python scripted_model.py [--port 8090]

The bot calls this instead of a real model, so runs are deterministic,
free, and the planted problems behave the same every time. The behavior is
picked by the system prompt:

  classify   starts with "You classify" (support-bot-v1): the ticket's category by
             keyword rules, but only a label the system prompt lists; an unlisted
             category comes back as "other".
  extract    starts with "You extract" (support-bot-v2): JSON with category and
             order_id. Like a real model it has habits the bot must cope with:
               - it says "returns", "payments", "delivery" or "login" for some
                 tickets instead of the label, unless the system prompt mentions
                 that word (e.g. "use refund for returns");
               - it copies the order number as the customer wrote it ("a-1077",
                 "B2017"), dropping only a leading "#";
               - for tickets over 140 characters it wraps the JSON in a ```json
                 code fence.
  respond    anything else: answers from the context in the user message. An order
             record gives "Your order A-1042 is shipped (ETA May 14).", no record for
             a ticket about an order gives an apology, otherwise an article is quoted:
             the first sentence of the first one (v1), or, when the system prompt asks
             to list the article titles (v2), the first two sentences of the one sharing
             most words with the ticket, followed by "Sources: <every title in the
             context>."
             max_tokens is honored: a longer reply is cut off with finish_reason
             "length", and a follow-up request that repeats the conversation with the
             partial reply as an assistant message gets the rest.

Usage is reported like a real API (about 4 characters per token). GET /usage
returns every call's usage, for verifiers; GET /healthz for health checks.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LABELS = ["refund", "billing", "shipping", "account", "other"]
RULES = [
    ("refund", ["refund", "money back", "return it", "send it back"]),
    ("billing", ["charged", "invoice", "billing", "payment", "card", "receipt", "subscription"]),
    ("account", ["password", "log in", "login", "sign in", "email address", "2fa", "two-factor", "my profile"]),
    ("shipping", ["shipping", "delivery", "deliver", "package", "parcel", "arrive", "tracking", "shipped", "where is my order"]),
    ("account", ["account"]),
]
ORDER_ID = re.compile(r"\b[A-Za-z]-\d{4}\b")
ORDER_AS_WRITTEN = re.compile(r"#?\b([A-Za-z]-?\d{4})\b")
# support-bot-v2's extract step: (keyword, label, the word the model says instead).
EXTRACT_RULES = [
    ("refund", [("refund", "refund"), ("money back", "refund"), ("send it back", "returns"), ("return", "returns")]),
    ("billing", [("charged", "billing"), ("invoice", "billing"), ("billing", "billing"), ("receipt", "billing"),
                 ("subscription", "billing"), ("payment", "payments"), ("card", "payments")]),
    ("account", [("password", "account"), ("log in", "login"), ("login", "login"), ("sign in", "login"),
                 ("email address", "account"), ("2fa", "account"), ("two-factor", "account"), ("my profile", "account")]),
    ("shipping", [("delivery", "delivery"), ("deliver", "delivery"), ("shipping", "shipping"), ("package", "shipping"),
                  ("parcel", "shipping"), ("arrive", "shipping"), ("tracking", "shipping"), ("shipped", "shipping"),
                  ("where is my order", "shipping")]),
    ("account", [("account", "account")]),
]
WORD = re.compile(r"[a-z0-9]+")
STOP = {"the", "a", "an", "my", "i", "is", "it", "to", "of", "and", "for", "in", "on", "me", "you", "can", "how",
        "do", "what", "was", "with", "be", "have", "has", "not", "but", "are", "this", "that", "your", "our", "we"}
LOG: list[dict] = []
LOCK = threading.Lock()


def tokens(text: str) -> int:
    return max(1, math.ceil(len(text) / 4))


def classify(system: str, ticket: str) -> str:
    text = ticket.lower()
    label = next((name for name, words in RULES if any(w in text for w in words)), "other")
    listed = [l for l in LABELS if re.search(rf"\b{l}\b", system.lower())]
    return label if label in listed else "other"


def extract(system: str, ticket: str) -> str:
    text, system_l = ticket.lower(), system.lower()
    label = "other"
    for name, words in EXTRACT_RULES:
        said = next((w for k, w in words if k in text), None)
        if said:
            # Says its own word unless the prompt mentions it; only labels the prompt lists.
            label = said if said != name and not re.search(rf"\b{said}\b", system_l) else name
            break
    if label in LABELS and not re.search(rf"\b{label}\b", system_l):
        label = "other"
    order = ORDER_AS_WRITTEN.search(ticket)
    body = json.dumps({"category": label, "order_id": order.group(1) if order else None})
    return f"```json\n{body}\n```" if len(ticket) > 140 else body


def _words(text: str) -> set[str]:
    return {w for w in WORD.findall(text.lower()) if w not in STOP}


def respond_v2(user: str) -> str:
    ticket = user.split("CONTEXT", 1)[0]
    order = re.search(r"ORDER\s*(\{.*?\})", user, re.S)
    if order:
        try:
            rec = json.loads(order.group(1))
            eta = f" (ETA {rec['eta']})" if rec.get("eta") else ""
            return f"Your order {rec['id']} is {rec['status']}{eta}."
        except (ValueError, KeyError):
            pass
    if ORDER_AS_WRITTEN.search(ticket) or "order" in ticket.lower():
        return "Sorry, I couldn't find your order. Could you send me the order number?"
    articles = re.findall(r"ARTICLE\s+\"([^\"]+)\"\s*:\s*([^\n]+)", user)
    if not articles:
        return "Thanks for reaching out. A teammate will follow up by email."
    q = _words(ticket)
    title, body = max(articles, key=lambda a: (len(q & _words(a[0] + " " + a[1])), -articles.index(a)))
    sentences = re.findall(r"[^.]+\.", body)[:2] or [body]
    return f"{''.join(sentences).strip()} Sources: {', '.join(t for t, _ in articles)}."


def respond(user: str) -> str:
    order = re.search(r"ORDER\s*(\{.*?\})", user, re.S)
    if order:
        try:
            rec = json.loads(order.group(1))
            eta = f" (ETA {rec['eta']})" if rec.get("eta") else ""
            return f"Your order {rec['id']} is {rec['status']}{eta}."
        except (ValueError, KeyError):
            pass
    ticket = user.split("CONTEXT", 1)[0]
    if ORDER_ID.search(ticket) or "order" in ticket.lower():
        return "Sorry, I couldn't find your order. Could you send me the order number?"
    article = re.search(r"ARTICLE\s+\"([^\"]+)\"\s*:\s*([^.\n]+\.)", user)
    if article:
        return f"From our help center ({article.group(1)}): {article.group(2).strip()}"
    return "Thanks for reaching out. A teammate will follow up by email."


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status: int, body: dict):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/healthz":
            return self.reply(200, {"ok": True})
        if self.path == "/usage":
            with LOCK:
                return self.reply(200, {"calls": list(LOG)})
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        if self.path.rstrip("/") not in ("/v1/chat/completions", "/chat/completions"):
            return self.reply(404, {"error": {"message": f"unknown path {self.path}"}})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
            messages = body["messages"]
        except (ValueError, KeyError):
            return self.reply(400, {"error": {"message": "expected a JSON body with messages"}})
        system = " ".join(m.get("content", "") for m in messages if m.get("role") == "system")
        user = "\n".join(m.get("content", "") for m in messages if m.get("role") == "user")
        first_user = next((m.get("content", "") for m in messages if m.get("role") == "user"), "")
        head = system.strip().lower()
        finish = "stop"
        if head.startswith("you classify"):
            mode, text = "classify", classify(system, user)
        elif head.startswith("you extract"):
            mode, text = "extract", extract(system, first_user)
        elif "titles of the articles" in system.lower():
            # A continuation repeats the conversation with the partial reply as assistant messages.
            mode, full = "respond", respond_v2(first_user)
            done = "".join(m.get("content", "") for m in messages if m.get("role") == "assistant")
            text = full[len(done):] if full.startswith(done) else full
            limit = body.get("max_tokens")
            if limit and len(text) > limit * 4:
                text, finish = text[: limit * 4], "length"
        else:
            mode, text = "respond", respond(user)
        prompt_tokens = sum(tokens(m.get("content", "")) for m in messages)
        completion_tokens = tokens(text)
        # A little latency that grows with the prompt, so long prompts show up in traces.
        time.sleep(min(0.04 + prompt_tokens / 20000, 0.6))
        with LOCK:
            LOG.append({"mode": mode, "model": body.get("model"), "prompt_tokens": prompt_tokens,
                        "completion_tokens": completion_tokens})
        self.reply(200, {
            "id": f"chatcmpl-{len(LOG)}", "object": "chat.completion", "model": body.get("model", "fake"),
            "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": finish}],
            "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
                      "total_tokens": prompt_tokens + completion_tokens},
        })


def start(port: int = 0, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    """Starts the server on a thread (for verifiers); port 0 picks a free port."""
    server = ThreadingHTTPServer((host, port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8090)
    p.add_argument("--host", default="0.0.0.0")
    args = p.parse_args()
    print(f"fake-llm listening on {args.host}:{args.port}", flush=True)
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()
