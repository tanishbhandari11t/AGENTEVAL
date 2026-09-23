# Failure taxonomy

Autopsy maps **observable** trace evidence to a **likely** category.

```
Observed events  →  Evidence  →  Inference (likely category)
```

Inferences are **not** proven causal claims. Reports always say *Likely category*.

## Categories

| Category | Typical evidence |
|---|---|
| `tool_selection_failure` | Missing required tools / unexpected tools |
| `argument_failure` | Invalid tool actions in trajectory |
| `retrieval_failure` | Required evidence not cited |
| `planning_failure` | Redundant loops / broken sequencing |
| `state_tracking_failure` | State-tagged task failed after tools ran |
| `error_recovery_failure` | ERROR in trace with no follow-up action, or run crashed |
| `answer_mismatch` | Final output failed success criteria |
| `other` | Insufficient evidence for a sharper label |

## Affected capabilities

Cases list task `capabilities` plus category-implied skills (e.g. tool selection) so capability reports stay aligned with autopsy.

## What we will not do

- Invent private chain-of-thought
- Assert “the agent failed because …” without evidence
- Replace deterministic evaluators with opaque LLM labels as the only signal
