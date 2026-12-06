# Socratic Dojo — UX design

**Status:** accepted direction, 2026-12-06
**Problem:** the first Practice screen was a classic problem page: statement wall,
editor, test list, tables. The engine was right, the surface was a LeetCode clone.

## Principle

One screen, one question, one action. Text is revealed only when the learner has
earned the next piece. The agent speaks in short lines; the kernel decides whether an
answer is right.

## The loop

```
hook ──► goal ──► invariant ──► move ──► code + tests ──► explain ──► proof
 (1 line) (1 sentence) (1 choice) (drag/click) (editor)     (3 chips)   (card)
```

- **hook** — one sentence of orientation, no statement.
- **goal** — "What are we looking for? One line." Keyword check, min words.
- **invariant** — multiple choice: what stays true each step. One option is right;
  each wrong option carries a specific correction, not "try again".
- **move** — the visual strip: array, two markers, current sum. "17 > 9. Which marker
  moves?" The learner clicks a marker; the strip animates; the invariant is shown as
  the surviving window.
- **code + tests** — the editor appears only now, pre-filled with the skeleton. Run
  tests; a failure shows the array state at the failing case, not a wall of JSON.
- **explain** — three chips, not an essay: invariant, complexity, one edge case.
  Each is one line and checked against the code.
- **proof** — a small card: four gates, the trophy or the next gate, and the scheduled
  review. No tables on the main path.

## Visual language

- Single column, max ~720 px, generous type, one primary action.
- The array strip is the hero: values as chips, `lo`/`hi` as handles, the window
  shaded, the sum shown live.
- Progress is four dots, not a dashboard.
- Colour is never the only signal: gates carry icon + word.
- Motion is small and purposeful: a pointer slides, the window shrinks, a gate fills.

## Where the text went

Long prose is available behind a single **"the full problem"** disclosure, for people
who want it. The default path never shows a paragraph before the learner has answered
the goal question.

## Evidence

Dojo answers are recorded as rows (`dojo_answer`) and folded into the explanation
evidence only when the code also passes tests. Answering the quiz without solving
never produces a mastery level.

## Screens after the redesign

- **Today** — one mission card, one CTA, one proof card, due-review chip. No metrics row.
- **Practice** — the dojo above.
- **Patterns** — a grid of "proof cards", not a table.
- **Review** — one card at a time, same strip when the pattern has a visual model.
- **Report** — claims as cards with a green/amber/red stamp, export behind approval.
- **Settings** — unchanged in structure, tightened copy.
