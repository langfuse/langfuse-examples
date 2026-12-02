"""Chat model calls (OpenAI chat-completions API at LLM_BASE_URL), traced as generations."""
from __future__ import annotations

import json
import os
import urllib.request

from langfuse import get_client

BASE_URL = os.environ.get("LLM_BASE_URL", "http://fake-llm:8090").rstrip("/")


def chat(name: str, model: str, messages: list[dict], **params) -> str:
    langfuse = get_client()
    with langfuse.start_as_current_observation(
        name=name, as_type="generation", model=model, input=messages, model_parameters=params
    ) as generation:
        body = json.dumps({"model": model, "messages": messages, **params}).encode()
        request = urllib.request.Request(
            BASE_URL + "/v1/chat/completions", data=body, headers={"content-type": "application/json"}
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
        text = data["choices"][0]["message"]["content"]
        usage = data.get("usage") or {}
        generation.update(
            output=text,
            usage_details={"input": usage.get("prompt_tokens", 0), "output": usage.get("completion_tokens", 0)},
        )
        return text
