"""Token-cost estimates used by tracing and the cost evaluator.

Prices are USD per token. They are indicative defaults for local
experimentation, not a billing source of truth.
"""

from __future__ import annotations

# (input_per_token, output_per_token)
MODEL_PRICING: dict[str, tuple[float, float]] = {
    "gpt-4o": (2.50 / 1_000_000, 10.00 / 1_000_000),
    "gpt-4o-mini": (0.15 / 1_000_000, 0.60 / 1_000_000),
    "gpt-4.1": (2.00 / 1_000_000, 8.00 / 1_000_000),
    "claude-sonnet-4": (3.00 / 1_000_000, 15.00 / 1_000_000),
    "claude-3-5-sonnet": (3.00 / 1_000_000, 15.00 / 1_000_000),
    "gemini-2.0-flash": (0.10 / 1_000_000, 0.40 / 1_000_000),
    "gemini-2.5-flash": (0.15 / 1_000_000, 0.60 / 1_000_000),
    "qwen-plus": (0.40 / 1_000_000, 1.20 / 1_000_000),
    "llama-3.1-70b": (0.35 / 1_000_000, 0.40 / 1_000_000),
    "default": (1.00 / 1_000_000, 3.00 / 1_000_000),
}


def resolve_pricing(model: str | None) -> tuple[float, float]:
    if not model:
        return MODEL_PRICING["default"]
    key = model.lower()
    if key in MODEL_PRICING:
        return MODEL_PRICING[key]
    for prefix, prices in MODEL_PRICING.items():
        if prefix != "default" and (key.startswith(prefix) or prefix in key):
            return prices
    return MODEL_PRICING["default"]


def estimate_cost(
    input_tokens: int,
    output_tokens: int,
    *,
    model: str | None = None,
) -> float:
    input_rate, output_rate = resolve_pricing(model)
    return input_tokens * input_rate + output_tokens * output_rate
