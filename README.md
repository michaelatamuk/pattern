# Pattern

**An agentic coach for coding-interview preparation.** Pattern owns the study loop:
goal → plan by pattern → daily mission → problem with Socratic hints → code and
tests → explanation in your own words → transfer variant → spaced review →
mastery update → plan adjustment.

Pattern is not a LeetCode clone, a problem bank or a chat wrapper. It is built
around one idea: **prove that you understand the pattern**, not that you solved
500 problems.

```
Today ──► Mission ──► Practice ──► Hint ladder ──► Tests ──► Explanation
  │                      │                                    │
  ├──► Plan              └──► Variant ──► Evidence ──► Mastery card
  ├──► Review ──► Recall ──► Variant re-solve
  ├──► Mock ──► Transcript ──► Feedback
  ├──► Patterns ──► Pattern detail ──► Weakness report
  ├──► Report ──► Claim review ──► Approve export (hash-bound)
  └──► Settings ──► Model, data, privacy
```

## Why it is different

- **Mastery is evidence-linked.** Every level is a pure projection over an
  immutable evidence ledger: solved problems, tests, complexity, explanation
  rubric, hints and timing. A claim whose numbers are not in the evidence is
  rejected; a claim without evidence is rejected.
- **Hints are policed.** Hints come in three Socratic levels plus a gated solution
  reveal. The server decides the level; the agent only phrases it. More than two
  hints caps mastery at *practiced*. A solution reveal removes independent credit.
- **Transfer, not memorisation.** A variant must be discriminative: its reference
  solution passes, and the original problem's accepted solution fails it unchanged.
- **Solved ≠ understood.** *Mastered* requires an independent solve, a passed
  variant, a verified explanation and a closed-book recall within 21 days.
- **Reviews are per pattern.** Intervals expand on success (1/3/7/21 days), reset
  on a lapse, interleave patterns and are capped before your interview date.
- **The plan adapts from evidence**, not from a streak counter. There is no streak
  to lose; a missed week rebuilds the mission.

## How it is built

- **Local-first.** One Python package, one SQLite database, one file store, no
  account. Everything runs on your machine; the model is optional.
- **Three surfaces.** A React web UI (`pattern serve`), a CLI (`pattern today`,
  `practice`, `review`, `report`, `mock`, `doctor`, ...) and a worker
  (`pattern worker`) that schedules reviews and catches up after downtime.
- **Agent owns the loop, kernel owns correctness.** The agent plans, asks, phrases
  hints, drafts variants and runs mocks. The deterministic kernel owns test
  verdicts, hint levels, mastery arithmetic, review dates, claim validation and
  approval hashes.
- **Human at the edge.** Exporting or sharing a report and deleting data are
  hash-bound human approvals. The agent can prepare them, never approve or execute
  them.
- **A small ReAct runtime.** The agent loop is in this repository: typed tools, a
  tool-call budget, a persisted trace, question and approval interrupts, and resume
  from stored state. Any OpenAI-compatible tool-calling model works through one
  adapter; a scripted provider keeps the tests model-free.

## Install

Requirements: Python 3.12 or 3.13. Node 20+ only if you want to rebuild the web UI.

```bash
git clone https://github.com/michaelatamuk/pattern
cd pattern
python -m venv .venv
.venv/Scripts/activate        # Windows;  source .venv/bin/activate elsewhere
pip install -e ".[dev]"
pattern doctor
pattern init
pattern serve
```

The web UI is built into the Python package, so `pattern serve` works without
Node. To change the UI:

```bash
cd web
npm install
npm run dev      # Vite on :5173, proxying /api to :8766
npm run build    # writes into src/pattern/interfaces/api/static/dist
```

Open <http://127.0.0.1:8766>.

## Configure a model (optional)

Pattern works offline: curated hints, the judge, reviews, mastery and reports are
deterministic. A model adds hint phrasing, variant generation, explanation
narrative and mock follow-ups.

```bash
# any OpenAI-compatible endpoint with tool calling
export PATTERN_LLM_API_KEY=...
export PATTERN_LLM_BASE_URL=https://api.openai.com/v1   # or your provider
export PATTERN_LLM_MODEL=gpt-4o-mini
```

The key is read from the environment only. It is never stored in the database,
returned by the API or written to logs. `pattern doctor` shows whether it is
configured, never its value.

## CLI

```text
pattern init [--demo]              create the local database and seed the catalogue
pattern serve                     local web UI (and worker unless --no-worker)
pattern doctor                    runtime, model, database, judge and web build
pattern worker [--once]           schedule reviews and rebuild the daily mission
pattern today                     today's brief
pattern plan [--generate]         show or generate the pattern plan
pattern practice start|show|test|hint|reveal|explain|finish
pattern review due|complete
pattern report [--draft] [--export FILE]
pattern mock start|answer|finish
pattern approvals list|decide|execute
pattern ask "..."                 run the coach on an open goal
pattern backup | export
```

## Sources and content

Pattern does not scrape or redistribute LeetCode, NeetCode or company problem
sets. The catalogue contains **original problems written for this project**
(attribution "Pattern original", license `original`), user-provided problems and
generated variants. A user-pasted problem URL can be imported as a single page:
Pattern fetches exactly that URL once, never crawls the site, and stores the text
only after you review it. Company tags are user-provided or licensed only.

## Privacy

- Local by default: SQLite at `~/.pattern/pattern.db` (or `PATTERN_HOME`).
- Nothing leaves the machine unless you configure a model. Then the prompts you
  trigger are sent to the provider you chose.
- Logs redact secrets; traces are retained 30 days by default and configurable.
- Data export and a hash-bound delete path exist in the app and CLI.
- SQLite is plaintext at rest; protect the home directory with OS permissions and
  disk encryption if that matters to you.

## Security and limitations

Pattern is an early, local-first prototype. Read [SECURITY.md](SECURITY.md) for the
threat model. Known limitations:

- The code judge is a **reliability boundary**, not a container-grade sandbox:
  temp directory, environment allowlist, closed stdin, timeout, output cap and a
  Windows Job Object (memory cap, kill-on-close). Do not use it to run code from
  people you do not trust.
- Python is the first-class judge language; others run only stdin/stdout tests
  when their runtime is installed.
- Mastery is a **v0 heuristic**, not a psychometric instrument or an interview
  guarantee.
- Postgres is a documented seam, not an implemented backend in v0.
- The web UI is verified by typecheck/build and API tests; browser smoke tests
  are a manual checklist until Playwright is added.
- Mock interviews are text-only and formative.

## Docs

- [Architecture](docs/architecture.md)
- [User guide](docs/user-guide.md)
- [Product plan](docs/plan/pattern-product-plan.md)
- [Critique round 1](docs/critique/critique-round-1.md)
- [Decision log](docs/decisions/decision-log.md)
- [Project decision sheet](docs/decisions/project-sheet.md)

## Develop

```bash
pytest -q                 # 96 tests, no network, no live model
ruff check src tests
mypy
cd web && npm run build
```

## License

MIT. See [LICENSE](LICENSE).
