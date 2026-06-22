"""AI integration layer.

Wraps the Anthropic Claude API to add two LLM-powered features to the backend:

* ``describe_asset`` — generate a short, friendly description / alt-text for an
  uploaded image.
* ``suggest_tags``   — classify free text into a small set of tags.

The module degrades gracefully: if the ``anthropic`` package isn't installed or
no ``ANTHROPIC_API_KEY`` is set, it returns a deterministic local fallback so
the rest of the API (and the test suite) keeps working offline.
"""

from __future__ import annotations

import os
from functools import lru_cache

MODEL = "claude-opus-4-8"


@lru_cache(maxsize=1)
def _client():
    """Build a cached Anthropic client, or return None if unavailable."""
    if not os.getenv("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
    except ImportError:
        return None
    return anthropic.Anthropic()


def available() -> bool:
    """True when live Claude calls can be made."""
    return _client() is not None


def describe_asset(filename: str, content_type: str) -> str:
    """Return a one-sentence description for an uploaded asset."""
    client = _client()
    if client is None:
        return _fallback_description(filename, content_type)

    message = client.messages.create(
        model=MODEL,
        max_tokens=200,
        thinking={"type": "adaptive"},
        system=(
            "You write concise, friendly alt-text for uploaded files. "
            "Respond with a single sentence, no preamble."
        ),
        messages=[
            {
                "role": "user",
                "content": (
                    f"Write alt-text for a file named '{filename}' "
                    f"with content type '{content_type}'."
                ),
            }
        ],
    )
    return next((b.text for b in message.content if b.type == "text"), "").strip()


def suggest_tags(text: str, choices: list[str]) -> list[str]:
    """Classify ``text`` into zero or more of ``choices`` using the model."""
    client = _client()
    if client is None:
        return _fallback_tags(text, choices)

    message = client.messages.create(
        model=MODEL,
        max_tokens=200,
        thinking={"type": "adaptive"},
        messages=[
            {
                "role": "user",
                "content": f"Text: {text!r}\nPick the matching tags.",
            }
        ],
        output_config={
            "format": {
                "type": "json_schema",
                "schema": {
                    "type": "object",
                    "properties": {
                        "tags": {
                            "type": "array",
                            "items": {"type": "string", "enum": choices},
                        }
                    },
                    "required": ["tags"],
                    "additionalProperties": False,
                },
            }
        },
    )

    import json

    payload = next((b.text for b in message.content if b.type == "text"), "{}")
    return json.loads(payload).get("tags", [])


# ----- offline fallbacks -----------------------------------------------------

def _fallback_description(filename: str, content_type: str) -> str:
    kind = content_type.split("/")[0] if "/" in content_type else "file"
    return f"A {kind} named {filename}."


def _fallback_tags(text: str, choices: list[str]) -> list[str]:
    lowered = text.lower()
    return [c for c in choices if c.lower() in lowered]
