# Demo walkthrough

A ten-minute tour of the two-pointers vertical slice, from a fresh data home to an
approved export. Everything here is local; no model key is required.

## 1. Start clean

```bash
cd pattern
python -m venv .venv
.venv/Scripts/activate            # or source .venv/bin/activate
pip install -e ".[dev]"

python -m pattern --home .pattern-home init --demo
python -m pattern --home .pattern-home serve --port 8771 --no-open
```

`init --demo` seeds a clearly fictional profile (backend, 6 weeks, 8 h/week) and a
plan. Open <http://127.0.0.1:8771>.

## 2. Today

You should see:

- mission `Today: Two pointers`, with the loop steps and owners;
- four metrics: readiness, due reviews, patterns with evidence, transfer rate;
- the "model not configured" notice — honest, not an error;
- the week plan, with patterns that have content first.

Mark a step done and watch the mission event log update.

## 3. Practice

Open **Practice** → **Pair sum in a sorted shelf**. The workspace is split:

- left: statement, example, constraints, attribution and license;
- right: editor, timer, hint count, and a dock with **Tests / Hints / Explain**.

### Hint ladder

Press **Hints**. The first rung (*nudge*) is available. The second rung (*structure*)
is locked until you write code or an explanation. Ask for rung 1 and read it: it asks
a question, it does not give the answer.

### Tests

Paste this into the editor and press **Run tests**:

```python
def pair_sum_sorted(prices, target):
    lo, hi = 0, len(prices) - 1
    while lo < hi:
        total = prices[lo] + prices[hi]
        if total == target:
            return [lo, hi]
        if total < target:
            lo += 1
        else:
            hi -= 1
    return []
```

Six cases pass. Deliberately break it (`return []`) and see the per-case expected vs
actual. Add a custom case as JSON in the box below the results.

### Explain

Open **Explain**. Write the approach, complexity, an edge case, an alternative you
rejected, and a counterfactual. Submit. The rubric is anchored: it tells you exactly
which of those is missing before you record anything.

### Finish

Press **Finish session and record evidence**. You get the summary card: tests, hints,
evidence items, next review interval, and the mastery gates that are still open.

Because you used a hint, this is `assisted_solution` — capped below *mastered*. That
is the point: the ledger is honest.

## 4. Review

Open **Review**. The session scheduled a review. To try it now:

```bash
python -m pattern --home .pattern-home review due
```

Complete it with a variant solution from the review page; the next interval expands
to three days. A wrong answer resets it to one.

## 5. Patterns and mastery

**Patterns** → **Two pointers**. The graph has 18 patterns; two have full content:
two pointers (five problems) and sliding window (two), each with a dojo and verified
variants. You can see:

- the level and score projected from evidence;
- the gates (independent solve, variant, explanation, recent recall);
- the evidence ledger table: kind, weight, quality, contribution;
- the reasons the level is not higher.

Nothing here is a stored number copied from a counter; it is recomputed from evidence.

## 6. Report and approval

**Report** → **Draft from evidence**. Each pattern claim is validated against the
ledger and marked `grounded`, `needs_review` or `rejected`.

Press **Request export**. An approval appears with:

- the exact payload (report id, report hash, file name);
- the full `sha256` payload hash;
- **Approve exact payload**, **Reject**, then a separate **Execute once**.

The agent cannot approve its own request. Change the report and execution refuses:
the hash no longer matches.

## 7. Agent (optional, needs a model key)

```bash
export PATTERN_MODEL_API_KEY=...
export PATTERN_LLM_MODEL=gpt-4o-mini
```

Then ask the coach from the top bar or `python -m pattern ask "what should I do today?"`.
Watch the run trace: tool calls with arguments and results, the interrupt card when it
needs an answer, and the persisted state after resume.

Without a key, the same tools are exercised by the scripted provider in the tests.

## 8. CLI parity

```bash
python -m pattern --home .pattern-home today
python -m pattern --home .pattern-home plan
python -m pattern --home .pattern-home practice start --problem prob_pair_sum_sorted
python -m pattern --home .pattern-home practice test ses_... --file solution.py
python -m pattern --home .pattern-home report --draft
python -m pattern --home .pattern-home approvals list
python -m pattern --home .pattern-home worker --once
python -m pattern --home .pattern-home doctor
```

## What to check as a reviewer

- Does any mastery claim lack a linked evidence row? It should be rejected.
- Can a hint be obtained above the allowed level? It should be locked.
- Can an approval be executed twice or against a changed payload? It should refuse.
- Does a failed variant leave the pattern "mastered"? It should not.
- Does the app work with no model key? It should, with deterministic hints.
