"""Removes personal data from tickets before they reach a model."""
from __future__ import annotations

import re

CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")


def redact(text: str) -> str:
    """Card numbers and email addresses become placeholders; everything else is kept."""
    text = CARD.sub("[card number]", text)
    return EMAIL.sub("[email]", text)
