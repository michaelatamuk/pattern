# Pattern identity

**Metaphor:** a blueprint, not a notebook. Pattern is about structure you can see:
windows, invariants, pointers, proofs.

## Why not the scout palette

The first build borrowed warm paper, moss green and a serif display face from the
reference project. That reads as "calm editorial assistant", which is scout's
product, not Pattern's. Pattern needs precision: cool paper, ink, one signal colour,
monospace for anything the kernel decides.

## Tokens

| Token | Light | Dark | Meaning |
|---|---|---|---|
| `--bg` | `#F1F3F4` | `#0A0C0D` | cool graph paper |
| `--surface` | `#FFFFFF` | `#111517` | cards |
| `--ink` | `#0B0F10` | `#EDEFEE` | text |
| `--muted` | `#5F6B6D` | `#9AA6A6` | secondary |
| `--line` | `#D7DEDC` | `#232A2C` | hairlines |
| `--signal` | `#1B4DFF` | `#6C8CFF` | action, active invariant |
| `--proof` | `#00875A` | `#3DDC97` | grounded evidence |
| `--warn` | `#A85B00` | `#E0A458` | needs review |
| `--bad` | `#B3261E` | `#F27B72` | rejected |

Geometry: 6 px radius, 1 px borders, no floating shadows. Typography: system sans for
prose and headings (tight tracking, weight 600), monospace for labels, numbers and
anything deterministic. No serif.

## Signature

- A faint 24 px grid on the page background, like drafting paper.
- A horizontal top bar instead of a left rail. The rail was another project's shape.
- Numbers always monospace and tabular, so evidence looks like data, not prose.
- The four dojo dots are the only progress ornament; no dashboards on the main path.
- Mastered is a stamp: a bordered, slightly rotated proof mark, not a green pill.

## Rules

1. One signal colour per screen. Blue means "act or observe"; green means "proven".
2. Colour never carries meaning alone: every state has an icon or a word.
3. A card holds one idea. If it needs two, it is two cards.
4. Long prose lives behind a disclosure. The default path is one question.
