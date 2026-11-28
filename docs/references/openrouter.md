# OpenRouter: what the factory relies on

**Last checked: 2026-11-27**, against OpenRouter's docs and its public models
API. Prices, model ids and provider lists change often, so re-check (commands
at the bottom) before trusting the numbers.

Used by `factory/worker.py` (builder), `factory/llm.py` (reviewers and spend),
`factory/openrouter.sh` and `.github/workflows/factory.yml`.

## Two doors, two formats

| Format | Base URL | Used for |
|---|---|---|
| Anthropic Messages | `https://openrouter.ai/api` | Claude Code and the Agent SDK. They add `/v1/messages` themselves, and `/api/v1` here gives a 404. |
| OpenAI Chat Completions | `https://openrouter.ai/api/v1` | The reviewers, via the `openai` library with `base_url` |

## Claude Code and the Agent SDK through OpenRouter

These are the settings from OpenRouter's Claude Code guide. Its Agent SDK page
uses the same three.

```sh
ANTHROPIC_BASE_URL=https://openrouter.ai/api
ANTHROPIC_AUTH_TOKEN=$OPENROUTER_API_KEY   # sent as Authorization: Bearer
ANTHROPIC_API_KEY=""                      # "must be explicitly empty" (it's sent as x-api-key)
```

- **Models are chosen by role:** `ANTHROPIC_DEFAULT_OPUS_MODEL`, `_SONNET_`,
  `_HAIKU_` (also `_FABLE_` and `CLAUDE_CODE_SUBAGENT_MODEL`), each set to an
  OpenRouter id such as `anthropic/claude-opus-5.5`. The guide doesn't say
  whether Anthropic's own ids (`claude-opus-5-5`) are accepted.
- **Caveat, quoted from the guide:** "only guaranteed to work with the
  Anthropic first-party provider". To pin it there, create an OpenRouter
  preset with `provider.order: ["anthropic"]` and use `@preset/<name>` as the
  model.
- **Billing:** charged to your OpenRouter credits. Claude Code's
  `total_cost_usd` is its own estimate, not OpenRouter's figure.

## Chat Completions options the reviewers use

```python
response_format={"type": "json_schema",
                 "json_schema": {"name": "verdict", "strict": True, "schema": VERDICT}}
extra_body={"reasoning": {"effort": "high"},
            "provider": {"require_parameters": True}}
```

- **Structured outputs:** supported by "select models", and per provider. Some
  providers enforce the schema strictly; others treat it as a strong hint. So
  `llm.py` validates the verdict itself.
- **`provider.require_parameters`:** only providers that support every
  parameter in the request get it. The default is `false`.
- **`reasoning.effort`:** one of `max`, `xhigh`, `high`, `medium`, `low`,
  `minimal`, `none`. Claude accepts `low` to `max`; `minimal` is sent as
  `low`, and `none` is rejected.
- **`finish_reason`:** normalized to `stop`, `length`, `tool_calls`,
  `content_filter` or `error`. The raw value is in `native_finish_reason`.
  Docs don't say how Anthropic's `refusal` maps. `llm.py` treats anything but
  `stop` as ERROR.
- **Optional headers:** `HTTP-Referer` and `X-Title` (or
  `X-OpenRouter-Title`). They label the app in your OpenRouter activity.

## Cost and spend

- **Every response's `usage` includes `cost`, in USD credits**, by default.
  `usage: {include: true}` is deprecated. Fields: `prompt_tokens`,
  `completion_tokens`, `total_tokens`, `cost`, `cost_details`,
  `prompt_tokens_details.cached_tokens` and
  `completion_tokens_details.reasoning_tokens`.
- **`GET /api/v1/key`** returns `data.usage`, `limit`, `limit_remaining`,
  `limit_reset` and `usage_daily/weekly/monthly`. `llm.key_spend()` reads it.
- **`GET /api/v1/generation?id=<id>`** returns `total_cost` and the provider
  used for a single generation.
- **Fees:** "no markup on inference pricing". Buying credits costs 5.5% by
  card ($0.80 minimum), or 5% in crypto.

## Routing, fallbacks, privacy

- **Provider fallback for the same model** is on by default
  (`allow_fallbacks`). If a provider errors, OpenRouter tries the next one.
- **Model fallback:** `"models": [primary, backup, …]`. It triggers on errors
  such as context length, moderation, rate limits and downtime. Docs don't say
  whether a model's own refusal triggers it. The factory doesn't use it.
- **Privacy:**
  - "Prompt and completion are not logged by default."
  - `provider.data_collection: "deny"` uses only providers that don't collect
    data.
  - `provider.zdr: true` uses only Zero Data Retention providers.
  - `provider.only` / `provider.order` choose specific providers.

## Models the factory uses (checked 2026-11-27)

Prices are $ per million tokens, input / output.

| Model id | Role | Price | Providers that support JSON schema + reasoning + max_tokens |
|---|---|---|---|
| `anthropic/claude-opus-5.5` | builder (opus role), spec reviewer | $4 / $20 | 5 of 6: Anthropic, Azure, Claude Platform on AWS, Google |
| `anthropic/claude-sonnet-5.5` | builder (sonnet role) | $2 / $10 | not checked |
| `anthropic/claude-haiku-5.5` | builder (haiku role) | $0.10 / $0.50 | not checked |
| `google/gemini-4-argon` | security reviewer | $2 / $10 | 5 of 5: Google, Google AI Studio |
| `openai/gpt-5.6-sol` | quality reviewer | $4 / $20 | 4 of 5: Amazon Bedrock, Azure, OpenAI |
| `deepseek/deepseek-v4-pro-0813` | alternative reviewer | $0.11–$1.98 / $1.74–$5.94, by provider | 17 of 22. DeepSeek's own endpoint is among the 5 without JSON schema. |

A model's listed price is its cheapest provider's price. With
`require_parameters`, you may pay a different provider's price; the ledger
uses `usage.cost`, so it stays accurate.

## How to re-check

```sh
# all models: id, $/M in, $/M out, and whether they support json schema / reasoning / tools
curl -s https://openrouter.ai/api/v1/models | jq -r '.data[]
  | select(.id | test("^(anthropic|openai|google|deepseek)/"))
  | [.id, (.pricing.prompt|tonumber*1e6), (.pricing.completion|tonumber*1e6),
     ((.supported_parameters//[]) | map(select(.=="structured_outputs" or .=="reasoning" or .=="tools")) | join(","))]
  | @tsv'

# who serves one model, and what each provider supports
curl -s https://openrouter.ai/api/v1/models/deepseek/deepseek-v4-pro-0813/endpoints | jq -r '.data.endpoints[]
  | [.provider_name, .tag, (.pricing.prompt|tonumber*1e6), (.pricing.completion|tonumber*1e6),
     ((.supported_parameters//[]) | map(select(.=="structured_outputs" or .=="reasoning")) | join(","))] | @tsv'
```

## Sources

- Claude Code integration: https://openrouter.ai/docs/cookbook/coding-agents/claude-code-integration.md
- Claude Agent SDK: https://openrouter.ai/docs/guides/community/anthropic-agent-sdk.md
- OpenAI SDK: https://openrouter.ai/docs/guides/community/openai-sdk.md
- Structured outputs: https://openrouter.ai/docs/guides/features/structured-outputs.md
- Reasoning tokens: https://openrouter.ai/docs/guides/best-practices/reasoning-tokens.md
- Usage accounting: https://openrouter.ai/docs/cookbook/administration/usage-accounting.md
- Current key: https://openrouter.ai/docs/api-reference/api-keys/get-current-key.md
- Provider selection: https://openrouter.ai/docs/guides/routing/provider-selection.md
- Model fallbacks: https://openrouter.ai/docs/guides/routing/model-fallbacks.md
- Zero Data Retention: https://openrouter.ai/docs/guides/features/zdr.md
- FAQ (fees, logging): https://openrouter.ai/docs/faq.md
- API overview (`finish_reason`, headers): https://openrouter.ai/docs/api/reference/overview.md
