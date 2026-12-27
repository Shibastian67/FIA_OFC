# Fusion Core: model selector and effort policy

## Current model inventory

The first usable backend is one model path only:

- User-facing name: **Fusion Core**
- Base: `@cf/mistral/mistral-7b-instruct-v0.2-lora`
- Adapter: selected by the server-only `FUSION_LORA_ID` configuration
- State: the LoRA was trained and registered privately; both adapter assets were uploaded and a direct Workers AI inference succeeded on 2026-12-27. The public Worker remains disabled/pending because its client key and adapter ID are not configured there. A direct model test is not the same as a production deployment.

Do not show a multi-model dropdown until at least two independently usable Fusion variants exist. A list with one entry is unnecessary, and placeholder models must be marked clearly as unavailable rather than selectable.

When multiple Fusion variants become real, the server will expose stable public IDs and display labels. The browser may send only one of those IDs. The Worker must map each allowed ID to a fixed base model and adapter ID held in server configuration; it must never pass arbitrary client-provided model strings to Workers AI.

## Effort levels

| UI label | API value | Output budget | Intended behavior |
|---|---|---:|---|
| Ligero | `low` | 96 tokens | Short, direct answer |
| Equilibrado | `medium` | 160 tokens | Normal explanatory answer |
| Profundo | `high` | 256 tokens | Extra checking of assumptions/calculations and a fuller summary |

The Worker owns these limits. It ignores arbitrary token budgets supplied by the browser. Unknown effort values are rejected. The current upper bound is 256 tokens; increasing it requires a separate cost/limit review.

“Profundo” is a response-budget and instruction preset, not a promise that the model has gained more parameters or human-like hidden reasoning. It cannot transform the 7B model into a larger model.

## API contract

### `GET /api/health`

Returns current readiness and the supported effort levels. The UI only enables the effort selector when status is `ready`.

### `POST /api/chat`

Request body:

```json
{
  "messages": [
    { "role": "user", "content": "..." },
    { "role": "assistant", "content": "..." }
  ],
  "effort": "medium"
}
```

Accepted effort values: `low`, `medium`, `high`. The server adds its own system instruction and chooses the token budget. The public client cannot choose an arbitrary Workers AI model or LoRA ID.

## When to restore a model selector

Add it only after the second Fusion variant has:

1. A real trained/registered adapter or separately deployed model.
2. Evaluation against the current Fusion Core baseline.
3. A server-side allowlist entry.
4. A known resource/usage ceiling.
5. A verified health/readiness response.

Examples of future categories (not promises or existing models): a code-specialized Fusion variant, a general assistant variant, or a reasoning-oriented variant. These must be trained/configured and tested before appearing as selectable models.