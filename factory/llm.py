"""factory/llm.py: the only file that knows which AI provider is which.

The worker calls review() once per reviewer. Builders don't come through
here: they run on the Claude Agent SDK (see worker.py), which reports its own cost.
"""

import functools
import json
import os
from typing import Any

import anthropic
from anthropic.types.beta import BetaTextBlock

# $ per million tokens: (input, output). Check each provider's pricing page.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    # add your OpenAI model and its prices here
}

# Who reviews with what. Set FACTORY_SECOND_OPINION to an OpenAI model name
# to send the quality review to another model family.
REVIEWERS = {
    "spec": "claude-opus-5-5",
    "security": "claude-opus-5-5",
    "quality": os.environ.get("FACTORY_SECOND_OPINION", "claude-sonnet-5-5"),
}

REASON = {
    "type": "object",
    "properties": {
        "issue": {"type": "string"},
        "severity": {"type": "string", "enum": ["high", "medium", "low"]},
        "file": {"type": "string"},
        "line": {"type": "integer"},
        "fix_hint": {"type": "string"},
    },
    "required": ["issue", "severity", "file", "line", "fix_hint"],
    "additionalProperties": False,
}

VERDICT = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["GO", "NOGO"]},
        "reasons": {"type": "array", "items": REASON},
    },
    "required": ["decision", "reasons"],
    "additionalProperties": False,
}

Answer = tuple[dict[str, Any], int, int]  # (verdict, tokens in, tokens out)


def review(reviewer: str, prompt: str) -> dict[str, Any]:
    model = REVIEWERS[reviewer]
    provider = "anthropic" if model.startswith("claude-") else "openai"
    ask = ask_claude if provider == "anthropic" else ask_openai
    tokens_in = tokens_out = 0
    try:
        verdict, tokens_in, tokens_out = ask(model, prompt)
        if not isinstance(verdict, dict) or verdict.get("decision") not in ("GO", "NOGO", "ERROR"):
            verdict = error("unreadable verdict")
    except Exception as err:  # the SDKs already retried; whatever is left means fail
        verdict = error(repr(err))
    price_in, price_out = PRICES.get(model, (0.0, 0.0))
    return {
        **verdict,
        "reviewer": reviewer,
        "provider": provider,
        "model": model,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost_usd": round((tokens_in * price_in + tokens_out * price_out) / 1_000_000, 4),
    }


def error(why: str) -> dict[str, Any]:
    """ERROR counts as a failed review, the same as NOGO: unclear means fail."""
    reason = {"issue": why, "severity": "high", "file": "", "line": 0, "fix_hint": ""}
    return {"decision": "ERROR", "reasons": [reason]}


@functools.cache
def claude() -> anthropic.Anthropic:
    return anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the worker's environment


def ask_claude(model: str, prompt: str) -> Answer:
    # Streamed, because thinking is always on and a long review can outlast a plain request.
    with claude().beta.messages.stream(
        model=model,
        max_tokens=32000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # if a safety check declines, retry on another Claude model
        output_config={
            "effort": "high",
            "format": {"type": "json_schema", "schema": VERDICT},
        },
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        r = stream.get_final_message()
    used = (r.usage.input_tokens, r.usage.output_tokens)
    if r.stop_reason != "end_turn":  # a refusal, max_tokens...: don't guess
        return error(f"stop_reason: {r.stop_reason}"), *used
    text = next(b.text for b in r.content if isinstance(b, BetaTextBlock))
    return json.loads(text), *used


def ask_openai(model: str, prompt: str) -> Answer:
    from openai import OpenAI  # uv sync --extra second-opinion

    r = OpenAI().responses.create(  # reads OPENAI_API_KEY
        model=model,
        input=prompt,
        text={"format": {"type": "json_schema", "name": "verdict", "schema": VERDICT, "strict": True}},
    )
    used = (r.usage.input_tokens, r.usage.output_tokens) if r.usage else (0, 0)
    if r.status != "completed":
        return error(f"status: {r.status}"), *used
    return json.loads(r.output_text), *used
