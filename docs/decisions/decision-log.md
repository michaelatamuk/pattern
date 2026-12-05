# Decision log

Forward-only. Reversals add a new row; history is not rewritten.

| Date | Decision | Options | Choice | Why | Revisit |
|---|---|---|---|---|---|
| 2026-12-05 | Repository name | pattern, pattern-prep, pattern-coach | `pattern` | Available on GitHub; product name. | No |
| 2026-12-05 | Runtime | openjiuwen ReActAgent vs thin in-repo ReAct loop | Thin in-repo loop over a provider protocol | Installed openjiuwen (0.1.19) does not expose the playbook's ReActAgent module; Pattern needs a small, scriptable, local-first runtime. Contracts (tools, trace, interrupts, resume) are implemented and tested directly. | After v0 if multi-agent flows appear |
| 2026-12-05 | Model access | OpenAI-compatible provider + scripted provider | Both | One adapter covers most providers; scripted provider keeps CI model-free. | If a provider needs a native SDK |
| 2026-12-05 | Storage | SQLite vs Postgres | SQLite default | Local-first, one file, one process. Repositories keep a Postgres seam documented. | If hosted multi-user appears |
| 2026-12-05 | Web stack | React 19 + Vite + TS | React 19 + Vite + TS | Matches the factory reference and supports the practice workspace. | No |
| 2026-12-05 | Problem sources | Scraped bank vs own/user/generated | Own, user-provided, generated, public metadata | Copyright and terms; Pattern is not a bank. | If licensed content is acquired |
| 2026-12-05 | Judge isolation | Container vs subprocess | Subprocess temp dir + timeout + stripped env | No container dependency in v0; Windows limits documented. | Add container/isolate option |
| 2026-12-05 | Approval points | Report export/share, data delete | Hash-bound human approval | Playbook invariant; outbound actions need a human. | No |
| 2026-12-05 | First slice | All patterns vs two pointers | Two pointers, 5 problems | Prove the loop before widening. | After v0 slice |
