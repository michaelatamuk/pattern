<p align="center">
  <img src="docs/assets/pattern-icon.svg" width="82" alt="Pattern">
</p>

<h1 align="center">Pattern</h1>

<p align="center">
  <strong>An interview coach that makes you prove you understand the pattern.</strong><br>
  Not another problem bank. A loop that ends in evidence — not in a problem count.
</p>

<p align="center">
  <a href="https://github.com/michaelatamuk/pattern/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/michaelatamuk/pattern/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-1f6feb">
  <img alt="Local-first" src="https://img.shields.io/badge/local--first-no%20account-2f7d57">
  <img alt="MIT" src="https://img.shields.io/badge/license-MIT-2ea043">
</p>

---

## The problem with interview prep

You have 300 solved problems and still freeze on a graph question. You remember
Two Sum and cannot move it to a new surface. Every tool gives you the same three
things: a list, a solution, a streak. None of them can tell you whether you
actually understand anything.

Pattern is built around a different question: **what evidence would prove that you
understand this pattern?** Then it makes you produce that evidence.

<p align="center">
  <img src="docs/assets/today.png" width="900" alt="Pattern Today: one mission, one proof card, one action">
</p>
<p align="center"><sub>Today: one mission, one proof card, one action. No streak, no dashboard.</sub></p>

## The loop

```text
goal + timeline
   → plan by pattern
      → one small question
         → the loop, the invariant, the move
            → code + tests
               → your explanation, in three lines
                  → a variant with a different surface
                     → spaced review
                        → a mastery card that cites the evidence
```

### A session is not a page of text

Pattern asks **one question at a time**. It shows an array and two markers, not a
paragraph. The question says why it is asking, and gives an example of a good answer:

<p align="center">
  <img src="docs/assets/dojo.png" width="820" alt="Pattern dojo: one question, the array strip with lo and hi markers, and an example answer">
</p>

You answer. The next piece appears only then. The editor comes after the reasoning,
not before it. A wrong answer gets a specific correction, not "try again".

## Three commands

```bash
pip install -e .
pattern init --demo
pattern serve
```

Open <http://127.0.0.1:8766>. No API key, no account, no cloud. The curated hints,
the judge, reviews, mastery and reports all work offline. Connect a model in
Settings (stored encrypted with a local key) when you want the coach to phrase
hints, draft variants and run mock follow-ups.

## What makes it different

- **Mastery is a projection, not a counter.** Every level is recomputed from an
  immutable evidence ledger: test results, hints, timing, your explanation, a passed
  variant, a later recall. A claim whose numbers are not in the evidence is rejected.
- **Hints are policed.** Three Socratic levels plus a gated solution reveal. The
  server decides the level; the coach only phrases it. More than two hints caps the
  level at *practiced*. A reveal removes independent credit.
- **Transfer beats repetition.** A variant must be discriminative: its reference
  passes, and your original solution fails it unchanged. If you memorised, it shows.
- **Solved is not understood.** *Mastered* needs an independent solve, a passed
  variant, a verified explanation and a closed-book recall within 21 days.
- **No streak to lose.** Miss a week and the mission is rebuilt from your evidence,
  with no debt and no shame.

<p align="center">
  <img src="docs/assets/report.png" width="900" alt="Pattern report: evidence-linked claims with grounded and needs-review stamps">
</p>
<p align="center"><sub>Every claim is stamped against the ledger. Export needs a hash-bound human approval.</sub></p>

## Who it is for

A working engineer with a deadline and 5–10 hours a week, who can code but does not
yet *see* patterns. Not for: contest grinding, a certificate, a shared team
dashboard, or someone who wants the answer in the first minute.

## Status, honestly

Pattern is an early local-first prototype. Four patterns are complete end to end:
two pointers (five original problems), sliding window (two), binary search (two) and
stacks (two), with eleven verified transfer variants, hints, judge, explanation,
review, mastery, report, approval-gated export, a text mock and a mistake journal.
The web UI follows the one-question-at-a-time dojo across Today, Practice, Patterns,
Review and Report. The web UI is mid-redesign
toward the one-question-at-a-time dojo; Today and Report are next.

Known limits:

- the judge is a reliability boundary (temp dir, env allowlist, timeout, output cap,
  Windows Job Object), not a container sandbox — do not run strangers' code;
- Python is the only first-class judge language;
- mastery is a labelled v0 heuristic, not an interview guarantee;
- Postgres is a documented seam, not implemented;
- model-driven paths are covered by a scripted provider and a local fake
  OpenAI-compatible server (SDK, tool call, trace); a run against a real paid
  provider still needs to be recorded with your key.
## Under the hood

A modular monolith: pure domain kernel, SQLite with checksummed forward migrations,
application services shared by the API, CLI and worker, a small in-repo ReAct loop
with typed tools and persisted interrupts, and a React UI built into the Python
package. The agent plans and phrases; the kernel owns correctness, hint levels,
mastery arithmetic, scheduling and approval hashes.

Read [architecture](docs/architecture.md) · [user guide](docs/user-guide.md) ·
[the plan](docs/plan/pattern-product-plan.md) ·
[the critique](docs/critique/critique-round-1.md).

## Content and privacy

Original problems only, written for this project, plus your own imports and generated
variants. No scraping of LeetCode, NeetCode or company sets. A pasted URL is fetched
once, never crawled. Everything runs on your machine; if you configure a model, the
prompts you trigger go to that provider. The key is read from the environment and
never stored, logged or returned.

See [SECURITY.md](SECURITY.md) for the threat model and known limits.

## Develop

```bash
pytest -q          # no network, no live model
ruff check src tests
mypy
pattern verify-content   # every reference passes; every variant is discriminative
cd web && npm run build
cd web && npm run e2e     # Playwright smoke over the five primary screens
```

Contributions are welcome; read [CONTRIBUTING.md](CONTRIBUTING.md) first.

## License

MIT. See [LICENSE](LICENSE).
