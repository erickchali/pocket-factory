"""factory/llm.py: the only file that knows which model does which review.

Every call goes through OpenRouter: one key (OPENROUTER_API_KEY), one bill, and
any model family behind it, Claude, GPT and the rest. OpenRouter speaks the
OpenAI Chat Completions format, so the openai SDK talks to it.

The worker calls review() once per reviewer. Builders don't come through here:
they run on the Claude Agent SDK (worker.py), pointed at OpenRouter too.
"""

import functools
import json
import os
from pathlib import Path
from typing import Any

import httpx
from openai import OpenAI

OPENROUTER = "https://openrouter.ai/api/v1"

# Who reviews with what, as OpenRouter model ids (openrouter.ai/models).
# Three model families on purpose, so the reviewers don't all share the same
# blind spots. Same key, same bill. Each can be changed with an environment
# variable (in the app's environment, or a workflow's `env:`), for example
# FACTORY_QUALITY_MODEL=deepseek/deepseek-v4-pro-0813.
REVIEWERS = {
    "spec": os.environ.get("FACTORY_SPEC_MODEL") or "anthropic/claude-opus-5.5",
    "security": os.environ.get("FACTORY_SECURITY_MODEL") or "google/gemini-4-argon",
    "quality": os.environ.get("FACTORY_QUALITY_MODEL") or "openai/gpt-5.6-sol",
}

# The verdict every reviewer must return. Shared with factory/agent.sh (Codex reviews).
VERDICT = json.loads((Path(__file__).parent / "verdict.schema.json").read_text())


@functools.cache
def client() -> OpenAI:
    return OpenAI(
        base_url=OPENROUTER,
        api_key=os.environ["OPENROUTER_API_KEY"],  # from the worker's environment, never the page
        default_headers={"X-Title": "Pocket Factory"},  # optional: names the app in your OpenRouter activity
        timeout=600,
    )


def review(reviewer: str, prompt: str) -> dict[str, Any]:
    model = REVIEWERS[reviewer]
    tokens_in = tokens_out = 0
    cost = 0.0
    try:
        r = client().chat.completions.create(
            model=model,
            max_tokens=32000,
            messages=[{"role": "user", "content": prompt}],
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "verdict", "strict": True, "schema": VERDICT},
            },
            extra_body={
                "reasoning": {"effort": "high"},
                # Only route to a provider that honors every parameter above,
                # so the JSON schema is never silently dropped.
                "provider": {"require_parameters": True},
            },
        )
        if r.usage:
            tokens_in, tokens_out = r.usage.prompt_tokens, r.usage.completion_tokens
            cost = float((r.usage.model_extra or {}).get("cost") or 0)  # OpenRouter's own figure, in USD
        model = r.model or model  # the model that actually answered
        choice = r.choices[0]
        if choice.finish_reason != "stop":  # length, content_filter, error...: don't guess
            verdict = error(f"finish_reason: {choice.finish_reason}")
        else:
            verdict = json.loads(choice.message.content or "")
        if not isinstance(verdict, dict) or verdict.get("decision") not in ("GO", "NOGO", "ERROR"):
            verdict = error("unreadable verdict")
    except Exception as err:  # the SDK already retried; whatever is left means fail
        verdict = error(repr(err))
    return {
        **verdict,
        "reviewer": reviewer,
        "model": model,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost_usd": round(cost, 6),
    }


def error(why: str) -> dict[str, Any]:
    """ERROR counts as a failed review, the same as NOGO: unclear means fail."""
    reason = {"issue": why, "severity": "high", "file": "", "line": 0, "fix_hint": ""}
    return {"decision": "ERROR", "reasons": [reason]}


def key_spend() -> dict[str, Any]:
    """What OpenRouter has billed this key so far, and its credit limit. The real bill."""
    res = httpx.get(
        f"{OPENROUTER}/key",
        headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
        timeout=10,
    )
    res.raise_for_status()
    data = res.json()["data"]
    return {k: data.get(k) for k in ("usage", "limit", "limit_remaining", "limit_reset")}
