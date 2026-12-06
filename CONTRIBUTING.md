# Contributing to Pattern

## Setup

```bash
python -m venv .venv
.venv/Scripts/activate          # or source .venv/bin/activate
pip install -e ".[dev]"
cd web && npm install && cd ..
pattern init --demo
```

## The check before every push

```bash
pytest -q
ruff check src tests
mypy
pattern init --demo && pattern verify-content
cd web && npm run build
```

CI runs the same commands on Python 3.12 and 3.13.

## Ground rules

- Dependencies point inward: `interfaces → application → domain`; the domain
  imports nothing from adapters, agent, store or interfaces.
- The agent never decides test correctness, hint level, mastery, approval validity
  or scheduling. Those live in the domain kernel and are unit-tested.
- Every outbound action is an approval-gated tool. Never execute it inside the agent.
- Every mastery claim links to evidence. Never store a mastery score as the source
  of truth.
- New problems must include: title, statement, examples, constraints, starter
  code, tests whose reference solution passes, hints, a license and attribution.
- New variants must be discriminative: the reference passes and the parent's
  accepted solution fails unchanged. The seeding code enforces this.
- Write tests at the layer you changed: domain (pure), adapters (fixtures),
  application (temp database), API (TestClient), tools (contract), HITL
  (question/approval resume), worker (lease/catch-up).
- No live model or network in the default test run. Use `ScriptedProvider`.
- Never commit secrets, user code, personal data or scraped problem banks.

## Commit style

Short imperative subjects, for example `feat: hint policy caps mastery at practiced`.
Keep a change on the build spine from `docs/plan/pattern-product-plan.md`; if it is
not, explain why in the pull request.

## Problem content license

Only submit content you wrote or that you have the right to redistribute. State the
license in the problem record. Do not paste LeetCode/NeetCode/company statements.
