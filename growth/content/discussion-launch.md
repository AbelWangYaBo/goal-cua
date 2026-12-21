# Design feedback: help us define “verified outcomes” for computer-use agents

GoalCUA is an early-stage vision/RFC project about a different unit of success for computer-use agents: not “the click worked,” but “the requested artifact passed checks we agreed on before execution.”

**Current status:** vision, RFCs, and a local concept demo. There is no production runtime and no measured performance claim.

## The problem

A trajectory can look perfect while the outcome is wrong:

- a file saves with the wrong period;
- a form returns 200 but the change does not persist;
- an agent clicks through ten screens and produces a spreadsheet no downstream consumer can trust.

Screenshots and DOM changes are useful observations, but they are not a general definition of task completion.

## The direction

```text
Intent → Strategy → Plan → Execute → Verify → Audit
```

CUA is only one executor. An API, CLI, browser automation, or direct file operation may be safer for the same goal.

The central design object is an **Artifact Contract**: expected output, schema and invariants, allowed side effects, verification evidence, and failure semantics.

## What we need from you

Please share one concrete false-success case:

1. What was the task?
2. What did the old system treat as success?
3. What was actually wrong with the output?
4. What evidence was missing?
5. Should the system retry, replan, ask for approval, or stop?

You can also review:

- [RFC 001 — Artifact Contract](https://github.com/AbelWangYaBo/goal-cua/blob/main/growth/rfc/001-artifact-contract.md)
- [RFC 002 — Strict closed-loop execution](https://github.com/AbelWangYaBo/goal-cua/blob/main/growth/rfc/002-strict-closed-loop.md)
- [RFC 003 — Bounded RSI](https://github.com/AbelWangYaBo/goal-cua/blob/main/growth/rfc/003-bounded-rsi.md)
- [Benchmark v0.1](https://github.com/AbelWangYaBo/goal-cua/blob/main/growth/benchmark/v0.1.md)
- [Concept demo](https://abelwangyabo.github.io/goal-cua/growth/demo/)

Please do not post secrets, personal data, customer data, or unapproved company information. Synthetic or redacted cases are preferred.
