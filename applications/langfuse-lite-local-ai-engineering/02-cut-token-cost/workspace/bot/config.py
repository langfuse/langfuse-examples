"""Models, sampling and limits."""

EXTRACT = {"model": "gpt-4o-mini", "temperature": 0, "max_tokens": 120}
RESPOND = {"model": "gpt-4o", "temperature": 0.3, "max_tokens": 16}  # keep replies short and cheap

TOP_K = 3                 # help-center articles per reply
MAX_CONTINUATIONS = 8     # follow-up requests when a reply hits max_tokens
TIMEOUT_S = 30
