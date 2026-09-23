# Evaluation

## Philosophy

Prefer **deterministic** checks. Use LLM-as-judge only when structure cannot be checked exactly — and calibrate judges when you do.

## Evaluators

| Evaluator | Deterministic? | Measures |
|---|---|---|
| `task_success` | Yes (exact/contains/regex/json/list/criteria) | Did the agent solve the task? |
| `tool_accuracy` | Yes | Required tools used; extras; tool error rate |
| `trajectory` | Yes | Sequence coverage, redundancy, invalid actions, recovery |
| `groundedness` | Yes | Required evidence cited in retrieve/read steps |
| `hallucination` | Lexical (v0.4) | Contradiction / unsupported claims vs evidence |
| `latency` | Yes | Wall-clock vs budget |
| `cost` | Yes when tokens present | Estimated USD; **unavailable** if no usage |
| `llm_judge` | Optional | Offline rubric by default; HTTP judge if `AGENTEVAL_JUDGE=1` |

## Success criteria

Common criteria tokens:

- `correct_answer` — compare to `expected_output`
- `calculator_used` / `tool:name` — tool was invoked
- `abstention` — answer contains unknown/conflict/insufficient
- `citation` / `grounded` — required evidence present

## LLM judges

When enabled:

1. Judge returns `{score, passed, confidence, reason}`
2. Record judge model + mode in metadata
3. Use `JudgeCalibration` to compare human vs judge scores (agreement, MAE, bias)

Never treat a single judge score as ground truth without calibration notes.

## Adversarial cases we test

Wrong answer, empty answer, wrong/missing tool, tool error, redundant calls, missing citations, year contradictions, cost with/without tokens, latency over budget.
