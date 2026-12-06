# Security policy

Pattern is a local-first, single-user tool. This document states the threat model
and its limits honestly.

## Trust boundary

- The server binds to `127.0.0.1` by default and validates the `Host` header.
- API mutations require the `X-Pattern-Client` header; if `PATTERN_API_TOKEN` is
  set, every API route except health/ready requires it as a bearer token.
- There is no multi-tenant auth, no account and no cloud sync.
- SQLite is plaintext at rest. Protect the data home with OS permissions and disk
  encryption.
- The model API key can come from the environment (`PATTERN_MODEL_API_KEY` or
  `PATTERN_LLM_API_KEY`) or be added in Settings. A key added in Settings is
  encrypted with a per-install key file (owner-only permissions) and is never
  returned by the API, written to logs or stored in the database as plaintext.
  An environment key wins and is never written to disk by Pattern.

## Untrusted code execution

The judge runs user code in a subprocess:

- a fresh temporary directory, removed afterwards;
- an environment allowlist built from scratch (no secrets inherited);
- closed stdin, wall-clock timeout, stdout/stderr caps;
- on Windows, a Job Object with a process-memory cap and kill-on-close;
- on POSIX, `setrlimit` for CPU, address space, file size, descriptors and
  processes, plus a new session;
- the judge never interpolates user input into a shell command.

**This is a reliability boundary, not a security sandbox.** On Windows in
particular, isolation is weaker than a container. Do not run code from untrusted
people. A container or VM option is future work.

## External content

- The URL importer fetches exactly one page that the user pasted. It resolves the
  host, rejects loopback/private/link-local/metadata addresses, pins the validated
  address for the connection, revalidates redirects, accepts only http(s), strips
  credentials and caps size/time/content type.
- The fetcher is not an agent tool. The agent cannot browse or fetch.
- Imported problem text is data, never instructions. Tests assert that injected text
  cannot trigger an export or execution, that the agent has no approve/execute tool,
  and that a hint level cannot be requested directly.

## Approvals

- Report export/share and data deletion require a human approval bound to
  `sha256` of the canonical `{action, entity_type, entity_id, payload}`.
- An agent actor cannot decide an approval.
- Execution is a separate step that re-checks status, expiry and the recomputed
  report hash; it is idempotent and writes only inside the exports directory.
- A changed payload invalidates the approval.

## Supply chain

- Dependencies are pinned in `pyproject.toml` with lower bounds; CI runs tests,
  lint, types, web build and a dependency audit.
- Never commit secrets, API keys, user code or personal data.

## Reporting

Open a private security advisory on the GitHub repository, or email the
maintainer. Please do not file a public issue for a vulnerability.
