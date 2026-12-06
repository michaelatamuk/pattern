# User guide

## First run

```bash
pattern doctor        # check Python, database, judge, model key, web build
pattern doctor --test-model   # send one tiny prompt to the configured model
pattern init          # create ~/.pattern and seed the catalogue
pattern serve         # open http://127.0.0.1:8766
```

The web UI has Today, Plan, Practice, Patterns, Review, Mock, Report and Settings.
The CLI mirrors the same application services.

## Set a goal

In **Plan**, choose a target role, seniority, timeline in weeks, weekly hours and a
language, then **Generate plan**. Pattern orders patterns by prerequisite and your
evidence, spreads them across your timeline and sets weekly minutes.

You can change the goal at any time. Plan changes are recorded as a new plan version.

## Practice

**Practice** starts a session on the next problem from your plan, or one you pick.
The screen is a dojo: **one question at a time**, not a page of text.

1. **Goal.** "What should the function return? Say it in one sentence." The question
   says why it is asking and shows an example answer. You can ask for a hint instead.
2. **Invariant.** Choose what stays true on every step. A wrong option explains the
   specific misconception, not just "try again".
3. **Move.** The array strip shows the values, the `lo`/`hi` markers and the current
   sum. Choose which marker moves; the window and the feedback follow.
4. **Code.** Only now does the editor appear, with the skeleton. **Run tests**
   (Ctrl+Enter) runs the deterministic judge; a failure shows the expected and actual
   value per case. Custom cases can be added as a JSON array.
5. **Proof.** Three short lines: invariant, complexity, one edge case. They are checked
   against your code and become explanation evidence. An essay is not required.
6. **Record.** Finish creates evidence, updates mastery and schedules a review.

Hints are level-locked: nudge, structure, outline, then a gated solution reveal that
removes independent credit. Hints are counted across sessions; more than two caps the
level at *practiced*.

The full problem text (statement, all constraints) is available behind one
disclosure, for people who want it. It is not the default path.

## Patterns

The pattern graph shows 18 patterns grouped by family. Each tile shows a level and a
score; open one to see its gates, evidence components, problems and variants.
Levels:

- `untested` — no evidence
- `learning` — score below 0.35
- `practiced` — score at least 0.35
- `transferred` — a variant passed
- `mastered` — independent solve + variant + verified explanation + recent recall

More than two hints caps at practiced; a failed variant marks the pattern for review.

On a pattern page you can also record **your own read**: a confidence from 1 to 5, an
optional override level, and a short note. It is shown next to the computed level and
is never treated as evidence.

## Review

Reviews are per pattern at 1, 3, 7 and 21 days. A pass expands the interval, a lapse
resets it to one day. Reviews interleave patterns and never land after your interview
date. Pick a due review, read the recall prompt, solve the variant from memory, submit.

Above the queue there is a **mixed warm-up**: five problem statements without their
titles, and you name the pattern each one trains. It is discrimination practice, not
a score, and it never writes mastery evidence.

## Mock

**Mock** runs a text interview for a pattern: opening, clarifying questions,
complexity and edge-case follow-ups. Answer one at a time. The rubric is read from
your answers, not self-scored: it looks for a stated invariant, `O(...)` complexity,
a concrete edge case and a compared alternative. The result is formative feedback and
capped mastery evidence, not a hiring decision.

## Report

**Report** projects mastery per pattern, validates every claim against the evidence
ledger and shows readiness for your target role. A claim is `grounded`,
`needs_review` or `rejected`; rejected claims block export.

**Request export** creates a hash-bound approval. Approve the exact payload, then
execute it once. Execution re-checks the report hash and writes only inside
`~/.pattern/exports`. An agent can never approve its own request.

## Settings and data

Settings shows the model configuration (never the key), runtime diagnostics, backup,
JSON export and a deletion request. Deletion is an approval-gated outbound action.

## Model configuration (optional)

Easiest: open **Settings → Connect a coach model**, paste a key and choose a base URL
and model. The key is encrypted with a per-install key file and never returned by
the API.

Or use the environment, which wins over a saved key:

```bash
export PATTERN_MODEL_API_KEY=...      # or PATTERN_LLM_API_KEY
export PATTERN_LLM_BASE_URL=https://api.openai.com/v1
export PATTERN_LLM_MODEL=gpt-4o-mini
```

Without a key, Pattern still runs: hints are canonical offline text, the judge,
reviews, mastery and reports are deterministic. Variant generation and mock
follow-ups that need the model report a clean error instead.

## Importing a problem

Paste a problem URL in the Practice import box. Pattern fetches that one page (SSRF
guarded, size and time capped), extracts the text and shows it to you. It never
crawls the site and does not silently store content. Review the text, then create a
problem with your own tests. Do not import content you do not have the right to use.

## CLI quick reference

```text
pattern today
pattern plan --generate
pattern practice start --problem prob_pair_sum_sorted
pattern practice dojo ses_...
pattern practice answer ses_... --step goal --text "Find two indices whose sum is the budget"
pattern practice answer ses_... --step invariant --choice 0
pattern practice answer ses_... --step move --move right
pattern practice answer ses_... --step explain --lines "why sorted|O(n)|empty input"
pattern practice test ses_... --file solution.py
pattern practice hint ses_...
pattern practice explain ses_... --text "..." --counterfactual "..."
pattern practice finish ses_... --complexity "O(n)"
pattern review due
pattern review complete rev_... --file variant.py
pattern report --draft
pattern report --export report.md
pattern approvals list
pattern approvals decide appr_... approved
pattern approvals execute appr_...
pattern mock start --company Fictional --role backend
pattern worker --once
```

## Data home

`~/.pattern` (or `PATTERN_HOME`):

```text
pattern.db     SQLite database
config.toml    non-secret settings
exports/       approved report and data exports
backups/       database backups
logs/          redacted logs
```
