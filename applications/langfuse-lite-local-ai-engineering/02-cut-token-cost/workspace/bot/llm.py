"""Chat model calls (OpenAI chat-completions API at LLM_BASE_URL), traced as generations."""
from __future__ import annotations

import json
import os
import urllib.request

from langfuse import get_client

from .config import MAX_CONTINUATIONS, TIMEOUT_S

BASE_URL = os.environ.get("LLM_BASE_URL", "http://fake-llm:8090").rstrip("/")
CONTINUE = "Continue exactly where you stopped."


def _complete(name: str, messages: list[dict], params: dict) -> tuple[str, str]:
    """One request; returns the text and the finish reason."""
    langfuse = get_client()
    model = params["model"]
    settings = {k: v for k, v in params.items() if k != "model"}
    with langfuse.start_as_current_observation(
        name=name, as_type="generation", model=model, input=messages, model_parameters=settings
    ) as generation:
        body = json.dumps({"messages": messages, **params}).encode()
        request = urllib.request.Request(
            BASE_URL + "/v1/chat/completions", data=body, headers={"content-type": "application/json"}
        )
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            data = json.load(response)
        choice = data["choices"][0]
        usage = data.get("usage") or {}
        generation.update(
            output=choice["message"]["content"],
            usage_details={"input": usage.get("prompt_tokens", 0), "output": usage.get("completion_tokens", 0)},
            metadata={"finish_reason": choice.get("finish_reason")},
        )
        return choice["message"]["content"], choice.get("finish_reason") or "stop"


def chat(name: str, messages: list[dict], **params) -> str:
    """The model's full reply. A reply cut off at max_tokens is continued in follow-up requests."""
    text, finish = _complete(name, messages, params)
    for _ in range(MAX_CONTINUATIONS):
        if finish != "length":
            break
        follow_up = messages + [{"role": "assistant", "content": text}, {"role": "user", "content": CONTINUE}]
        more, finish = _complete(name, follow_up, params)
        text += more
    return text
