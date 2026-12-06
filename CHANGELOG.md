# Changelog

## 0.2.0 — 2026-12-06

### The dojo redesign

- Socratic Dojo: one question at a time (goal → invariant → move → proof), with a
  visual array strip and an example answer on every free-text step.
- Deterministic dojo step machine in the domain kernel, content in
  `resources/dojo/`, answers persisted per session.
- New visual identity: drafting-grid paper, top navigation, monospace data, one
  signal colour; favicon, title and meta tags.
- Model can be connected in Settings, with a live **Test connection**; the key is
  encrypted with a per-install key and never returned by the API. Environment keys
  still win.
- Second pattern end to end: sliding window with two original problems, dojo
  scenarios and verified variants.
- Third pattern end to end: binary search, including searching a monotone predicate
  (smallest capacity) rather than an index.
- Fourth pattern end to end: stacks, with nested brackets and a monotonic stack.
- Mixed warm-up in Review: name the pattern behind a problem; it never writes
  mastery evidence.
- A pattern page records the learner's confidence, an optional override and a note,
  kept apart from evidence.
- First run is a real onboarding: without a goal there is no mission, the worker
  waits, and Today explains the four steps before asking anything.
- Mock interviews compute the rubric from the transcript instead of self-scoring.
- Practice picker follows the plan topic; the planner prefers a direct continuation.
- Playwright smoke over Today, Dojo, Review, Report and Patterns, with a throwaway
  data home. It walks a full dojo session to recorded evidence and gates report
  export behind an approval.
- The dojo no longer writes an explanation automatically after tests; the proof
  step is always written by the learner.
- Prompt-injection test: injected problem text may make the model request an export,
  but the run only waits for approval and nothing is written. The agent has no
  approve or execute tool.
- The OpenAI-compatible path is tested over real HTTP against a local fake server,
  including a tool call and the trace.
- Judge results are written to a file, removing an output-capture race; a 60-run
  stress check is clean.
- Judge retries once on an infrastructure failure and waits ten seconds by default;
  a wrong answer is never retried.
- Today rebuilt around one mission and a proof card; Report claims are stamped
  cards; evidence is shown as receipts; review is one recall card at a time.
- README rewritten product-first with screenshots.

## 0.1.0 — 2026-12-06

First public version.

- Local-first Pattern home: SQLite, packaged migrations, checksummed forward-only schema.
- Pattern graph: 18 patterns with prerequisite edges, readiness and learning order.
- Mastery as a pure projection over an immutable evidence ledger, with structural gates,
  hint caps and claim validation.
- Practice loop: sessions, deterministic judge, custom test cases, three-level Socratic
  hints with a gated solution reveal, anchored explanation rubric.
- Transfer variants that must be discriminative, plus curated two-pointer content
  (5 original problems, 5 verified variants).
- Spaced review: 1/3/7/21-day expansion, lapse reset, interleaving, interview-date cap.
- Mastery report with evidence-linked claims and hash-bound export approvals.
- Text mock interviews, mistake journal, data backup/export/delete.
- Thin agent runtime: typed tools, trace, budgets, question and approval interrupts,
  resume from stored state; OpenAI-compatible provider and scripted provider.
- Worker with lease, catch-up and retention.
- FastAPI local API, CLI and React web UI (Today, Plan, Practice, Patterns, Review,
  Mock, Report, Settings, run trace).
- 96 tests: domain, judge, agent loop, providers, fetcher, application, API, tools,
  HITL and a full mission.
