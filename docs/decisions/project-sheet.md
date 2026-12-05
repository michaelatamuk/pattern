# Project decision sheet

See the full plan at `docs/plan/pattern-product-plan.md` section 1. This file keeps the playbook
template answerable at a glance.

| Question | Answer |
|---|---|
| Job the user hires the product to do | Turn an interview goal and calendar into daily practice that produces evidence of understanding, and adapt the plan from that evidence. |
| User and existing trust | A software engineer preparing alone; trusts their editor, tests and own explanations; distrusts problem lists and chat wrappers. |
| Top three outcomes | Pattern-based plan and daily mission; evidence-producing practice loop; honest mastery/readiness report. |
| Irreversible / outbound / costly / sensitive | Report export/share, data deletion, running untrusted code, fetching a pasted URL, paid model calls. |
| Judgement decisions | Pattern mapping, hint wording, explanation quality, variant fairness, mock interviewing, plan trade-offs. |
| Deterministic decisions | Test pass/fail, hint eligibility, mastery arithmetic, review dates, evidence validation, approval hashes, plan minutes. |
| Sensitive data | Target role/companies, code, explanations, mistake journal, mock transcripts, model key, local paths. |
| Tenancy | Local-first, single user. SQLite default; Postgres documented as optional. |
| Runtime / model | Python 3.12+ (dev 3.13), FastAPI, SQLite, React 19 + Vite; any OpenAI-compatible tool-calling model; scripted provider for tests. |
| Out of scope v0 | Marketplace, multi-agent teams, billing, tenancy, mobile app, vector DB, fine-tuning, model gateway, workflow builder, scraped problem bank. |
| Definition of done v0 | Two-pointers loop end-to-end with UI, CLI, worker, evidence, approvals and tests (plan section 15). |
| Stop / change direction if | Judge cannot run code safely; hint policy unenforceable; mastery claims cannot be evidence-linked; agent cannot recover from a tool error. |
| Three metrics | Transfer rate, evidence coverage, hint-adjusted independence. |

## Non-negotiables

- One runtime; local-first trust boundary; one composition root.
- Report export/share and data deletion are human-approved, hash-bound outbound actions.
- The agent never gets shell, arbitrary filesystem, browser or self-approval.
- The judge decides correctness; the agent never does.
- Pattern arithmetic is deterministic; the agent explains and adjusts within limits.

## Kill criteria

- A test result without running code.
- An approval reusable for a changed payload.
- A hint level granted outside policy.
- A mastery claim without linked evidence.
- Judge escape or silent timeout.
- Prompt injection reaching an outbound tool.
