# Architecture

Pattern is a modular monolith: one Python package, one SQLite database, one file
store, three entry points (web API, CLI, worker) and an optional model.

```
┌──────────────────────────────────────────────────────────────┐
│  React UI · CLI (pattern) · worker · API clients             │
└──────────────────────────┬───────────────────────────────────┘
┌──────────────────────────▼───────────────────────────────────┐
│  Interfaces: FastAPI routes, CLI commands, static UI          │
└──────────────────────────┬───────────────────────────────────┘
┌──────────────────────────▼───────────────────────────────────┐
│  Application services: profile · planning · missions ·       │
│  practice · hints · evidence · mastery · review · mock ·      │
│  report · approvals · data · catalog · journal               │
└───────────┬──────────────────────────────────┬───────────────┘
┌───────────▼──────────────┐      ┌────────────▼───────────────┐
│  Agent runtime           │      │  Worker / scheduler        │
│  ReAct loop, providers,  │      │  lease, due reviews,       │
│  tools, prompts, HITL     │      │  daily mission, catch-up   │
└───────────┬──────────────┘      └────────────┬───────────────┘
┌───────────▼──────────────────────────────────▼───────────────┐
│  Domain kernel: pattern graph · mastery · hint policy ·       │
│  evidence/claims · approvals · judge contract · scheduler ·  │
│  URL safety · IDs · clock · errors                           │
└──────────────────────────┬───────────────────────────────────┘
┌──────────────────────────▼───────────────────────────────────┐
│  Store: SQLite repositories · migrations · backup            │
│  Adapters: judge subprocess · OpenAI-compatible model · HTTP │
└──────────────────────────────────────────────────────────────┘
```

Dependency rule: `interfaces → application → domain`; `application → repositories →
store`; agent tools call application services, never HTTP or UI; the domain imports
nothing outward. The pattern graph is validated (no cycles, no unknown edges) when it
is loaded.

## Package layout

```text
src/pattern/
  config.py            settings, env-only secrets, layout
  log.py               redacting logger
  domain/              pure rules, no I/O
    errors.py ids.py clock.py
    patterns.py        taxonomy, prerequisite graph, readiness, learning order
    mastery.py         evidence → level projection, readiness heuristic
    hints.py           Socratic ladder and solution gate
    evidence.py        canonical JSON, evidence hash, claim validation
    approvals.py       payload hash, human actor, expiry, safe export path
    scheduler.py       spaced repetition, interleaving, interview cap
    judge.py           declarative test spec and result types
    urls.py            URL parsing rules for the single-page fetcher
  store/
    database.py migrate.py migrations/0001_initial.sql
    repositories/     catalog, learner, practice, governance, agent, ops
  application/
    context.py         composition root
    demo.py            catalogue seeding (licenses enforced, variants verified)
    profile.py planning.py missions.py progress.py
    practice.py review.py mock.py report.py approvals.py data.py
    catalog.py journal.py
  agent/
    loop.py            ReAct loop, tools, budgets, interrupts
    providers.py       OpenAI-compatible + scripted provider
    tools.py           typed tools calling application services
    prompts.py service.py runtime.py  adapters/
    judge.py           isolated subprocess judge
    fetcher.py         pinned, redirect-safe single-page fetch
  interfaces/
    api/app.py schemas.py
    cli/main.py
  worker/runtime.py    lease, catch-up, retention
web/                   React 19 + Vite + TypeScript
```

## Data model

Text ids with prefixes (`ses_`, `ev_`, `run_`, `appr_`), UTC ISO timestamps,
`created_at`/`updated_at`, JSON stored as text, forward-only checksummed migrations,
WAL mode and one connection per operation.

Core tables: `profile`, `pattern`, `pattern_edge`, `problem`, `variant`, `plan`,
`plan_item`, `mission`, `mission_step`, `mission_event`, `session`, `hint`, `evidence`,
`mastery_note`, `review`, `mock`, `journal`, `report`, `claim`, `approval`,
`agent_run`, `agent_message`, `agent_tool_call`, `agent_interrupt`, `worker_lease`,
`ops_run`, `audit_event`, `setting`, `meta`.

## The three boundaries

| Layer | Owns | Never does |
|---|---|---|
| Agent | planning, choosing tools, asking, phrasing hints, drafting variants, mock turns, narrative | decide test results, hint levels, mastery, approval validity, scheduling |
| Deterministic kernel | judge verdict, hint policy, mastery projection, review dates, claim validation, hashes, ids, persistence | open-ended interpretation |
| Human | approve/reject exports and deletion, own the explanation, set confidence | repeat what the system can verify |

## Evidence and mastery

Evidence rows are immutable and hash-addressed (`kind` + payload). Mastery is a
pure projection:

1. keep the best row per (kind, problem) and at most two rows per problem;
2. `score = min(1, Σ weight × quality)` over 0.35 independent, 0.10 assisted,
   0.20 explanation, 0.20 variant, 0.10 recall, 0.05 mock;
3. structural gates: `transferred` needs a variant; `mastered` needs an independent
   solve, a variant, a verified explanation and a recall within 21 days;
4. more than two hints caps at `practiced`; recency affects readiness and review
   priority, never a demotion.

A report claim is validated against the linked evidence rows and the deterministic
projection. Numbers that cannot be found make the claim `rejected`; missing
evidence rejects it outright. Export requires a hash-bound human approval.

## Socratic Dojo

`domain/dojo.py` is a deterministic step machine: **goal → invariant → move → explain**.
Specs live with the problem content (`resources/dojo/*.json`), so a new problem adds
questions without code. The server decides whether an answer is right and writes one
`dojo_answer` row per step; the web view renders one question at a time and the code
editor appears only after the reasoning steps. The existing session flow (judge,
explanation, evidence) runs between the move and the proof step, so the dojo never
replaces the evidence ledger.

## Verification

| Layer | What runs |
|---|---|
| Domain | pure rules: graph, mastery projection, hints, claims, approvals, scheduler, dojo |
| Adapters | judge (pass, fail, timeout, output bomb, spawn retry), fetcher (SSRF, redirects), providers (SDK parsing) |
| Application | profile → plan → mission → dojo → tests → evidence → review → report |
| API | health/ready, auth header, error shape, one mutation per resource, write-only model key |
| Tools | success, validation error, budget, trace, variant verification |
| HITL | question and approval resume, stale hash, agent-cannot-approve |
| Worker | lease, idempotent catch-up, retention |
| Provider wire | real HTTP against a local fake OpenAI-compatible server, tool call then answer |
| Browser | Playwright smoke over Today, Dojo, Review, Report, Patterns with a throwaway home |
| Content | `pattern verify-content`: every reference passes, every variant is discriminative |

The judge writes per-case results to a file rather than stdout, which removes an
output-capture race; `pytest tests/unit/test_judge.py` covers the failure paths and a
60-run stress loop is clean. CI runs lint, types, tests, content verification, the
web build, the browser smoke and a dependency audit.

## Agent runtime
`ReActAgent` takes a provider, typed tools, iteration and tool-call budgets and hooks
for messages and tool calls. Every model turn and tool result is appended to the run
state in SQLite. A tool may return an `interrupt` (question or approval); the run is
marked `waiting`, the interrupt is persisted, and `resume` appends the human response
and continues from stored messages. `ScriptedProvider` replays turns in tests, so no
live model is needed.

## Judge

Declarative specs (`function` or `stdio`), a harness that imports the user module and
reports per-case results, a subprocess with an environment allowlist, closed stdin,
timeout, output caps and platform resource limits. Variant tests are data with a
reference solution, verified before the variant is stored.
