# Critique round 1

Five independent critiques were run against `docs/plan/pattern-product-plan.md` before code:
product, learning science, architecture, security/legal and UX. This file records what was said
and what changed. A critique is advice, not authority: the reason for each accepted or rejected
change is recorded.

## Product critique

**Verdict:** the coaching loop is a real wedge, but "mastery" outruns the evidence and v0 is a
platform rather than a slice.

Accepted:
- Build the two-pointers slice first and do not count the wider surface as done until the loop
  works. The plan now separates the vertical slice from the v0 release surface.
- Add a content pipeline: every problem is a versioned YAML/JSON record with statement, tests,
  reference solution, license/provenance and pattern mapping; a validation test rejects a problem
  without a passing reference solution or with a missing license.
- Mastery is labelled a heuristic projection, not a measurement. Levels require an independent
  solve, a transfer variant and a verified explanation.
- Explanation becomes code-anchored: invariant, complexity justification, edge cases, rejected
  alternative, plus a counterfactual question. A pasted solution or a large paste event is
  recorded and cannot produce independent-solution evidence.
- Local report viewing is free; exporting/sharing outside the data home is the approval-gated
  outbound action. This resolves the "approval friction" objection while keeping the prompt's
  "approval before sharing" requirement.
- Practice accepts pasted/imported code and the CLI can run tests on a local file; the web editor
  is not the only path.

Partially accepted:
- The 90-second agent budget is a ceiling for the whole run, not a hint latency target. Canonical
  hints are instant; model phrasing is best-effort with a fallback. A 5-second hint target is added
  to the eval metrics, not hard-coded as a timeout.

Rejected:
- Cutting mock interviews and the report from v0 entirely: they are in the user's definition of
  done. They are sequenced after the slice instead of being removed.

## Learning-science critique

**Verdict:** evidence-first is right, but the weights/decay were a points heuristic, not mastery
learning.

Accepted:
- Weights are normalised to 1.0 and quality is `[0,1]`.
- Decay no longer demotes a level. Levels are structural gates over the evidence ledger; recency
  feeds readiness and review priority. This removes the contradiction where the 21-day review
  arrives exactly when mastery has decayed to the threshold.
- `mastered` requires at least one independent solution (0 hints, all tests), one transfer
  variant, one verified explanation and a closed-book recall within 21 days.
- Mock and mistake-journal evidence are capped; they can support but never carry a level.
- Variants must be discriminative: the parent's accepted solution must not pass the variant tests
  unchanged, the variant must include a reference solution that passes, and hidden tests are used.
- Reviews reset to 1 day on lapse, expand on success, interleave patterns, and are capped by the
  interview date.
- Explanation rubric is anchored and blind to hint text; no explanation credit after a solution
  reveal.
- Hints are counted across sessions per pattern; level 2 requires a written attempt.
- Per-problem evidence is capped to prevent grinding one problem.

## Architecture critique

**Verdict:** boundaries are strong; mastery reproducibility, judge isolation and run resume hide
correctness traps.

Accepted:
- Mastery is a pure projection over immutable evidence. No stored score is the source of truth;
  user confidence/override lives in a separate note table.
- Run state is persisted after every step; resume reconstructs from rows, not from an in-memory
  agent instance.
- Judge gets a Windows Job Object (kill-on-close, memory cap) and POSIX rlimits, an environment
  allowlist, closed stdin, output caps and process-tree kill. It is documented as a reliability
  boundary, not a security sandbox.
- Approval hashing gets canonical JSON with golden vectors, expiry, idempotent execution from the
  stored payload, and a human actor derived from the trusted request context.
- The pattern graph has one source of truth; claims and mission events are rows, not blobs.
- Worker uses DB-time leases and scheduled-slot idempotency keys.
- SSE is dropped in v0 in favour of polling. The tool surface for the slice is 8–10 tools.
- The provider claim is narrowed: one OpenAI-compatible adapter plus a scripted provider, with a
  conformance test; no "any provider" claim.

## Security / legal critique

**Verdict:** approve domain work; do not ship judge, fetcher or approval execution without the
following.

Accepted:
- Judge: env allowlist constructed from scratch, no secrets, process-tree kill, memory/CPU/wall
  caps, output caps, closed stdin, temp cleanup. Variant tests are declarative data with a
  reference solution, not arbitrary model-authored code.
- Fetcher: resolve all addresses, reject private/loopback/link-local/metadata, pin the validated
  address for the connection, revalidate every redirect, allow only http(s), strip userinfo, cap
  size/time/content type. The fetcher is not an agent tool.
- Approval: canonicalisation, expiry, idempotency, exact-path validation under the export dir,
  execution from the stored payload.
- Prompt-injection tests assert no outbound action, no fabricated evidence, no hint escalation and
  no settings change.
- Redaction in logs/traces/errors; retention matrix; export excludes secrets.
- Deletion covers database (secure_delete + VACUUM), backups, exports and logs, with a hash-bound
  scope.
- Per-problem license/provenance is enforced by the catalogue.
- UI sanitises markdown, forbids raw HTML and sets CSP; the client token is required on all API
  routes except health/ready.
- SQLite is documented as plaintext at rest; Python is the only first-class judge language in v0.

## UX critique

**Verdict:** domain thinking is strong; the practice screen is under-designed.

Accepted:
- Practice is wireframed: statement/editor split, bottom dock with Tests / Hints / Explanation,
  pinned hint transcript.
- Hint ladder shows all rungs, locked reasons and the independence cost; solution reveal needs a
  typed confirmation.
- Explanation has a draft → rubric feedback → confirm-as-evidence step.
- Today has one primary CTA, mission progress, a review chip and a shame-free catch-up variant.
- Approval card shows a readable field table, hash fingerprint, collapsed JSON and a stale banner.
- Accessibility baseline: focus order, `aria-live` for test results, text+icon mastery labels,
  pausable timer, keyboard operation.
- First slice UI: Today → Practice → session summary/mastery card → Review, plus the approval card
  as the report-export stub. Mock, pattern graph and full report follow.

## What did not change

- The local-first trust boundary, deterministic judge, evidence ledger, human approvals, no
  scraping, and the agent/deterministic split were consistently praised and are unchanged.
- Company tags remain user-provided or licensed only.
- The runtime stays a thin in-repo ReAct loop; the openjiuwen decision is recorded in the decision
  log with the installed-version evidence.
