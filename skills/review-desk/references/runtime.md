# Runtime and local data

Use Python 3.10+ and a free loopback port. Browsing and review storage work without Codex or network access; discussions, summaries, and group suggestions additionally require `codex` on PATH, `codex login`, and normal service access. Requests consume the signed-in account's usage. User configuration/MCP integrations are disabled; ephemeral read-only invocations are instructed not to use tools or inspect source. Answers use the supplied material and discussion, not an independent verification of source claims.

The server requires Host/Origin checks and a session token for writes, escapes input HTML, and serves a fixed asset allowlist. It has no multi-user authentication: keep it on localhost. No external assets or analytics are loaded.

Each item body and draft supports up to 1,000,000 characters. Prepared workspace and selected Markdown files support up to 20 MB of UTF-8 text. If source material exceeds these bounds, ask the user how to scope or split it; never silently truncate or omit it.

## Storage

- Input prepared by Codex: `<root>/.review-desk/workspace.json`.
- New workspace review data: `<root>/.review-desk/review.sqlite3`.
- Existing `<root>/.issue-desk/review.sqlite3` is reused automatically when present. An explicit `--data-dir` selects another existing storage directory, such as an older app's `data` folder.
- New selected output: `<root>/selected-items.md`. An existing `selected-issues.md` is reused for compatibility. Use `--output <path>` to select a different file explicitly.
- Prompts and grouping edits made in the app are persisted with the review data; preserve that database as well as the input manifest.

Reports and prepared inputs are read at startup. Restart to pick up source changes; keep item IDs stable so conversations and drafts remain attached. Source fingerprints flag changed material for fresh review.

## Existing installations

Back up the SQLite database and selected Markdown together before a requested migration. Reuse the same root, IDs, database, and selected output. Do not run two servers against the same database/output. Preserve unsaved browser text before restarting, then reload because the write token changes.

The `$issue-desk` skill and its `scripts/server.py` entrypoint forward to Review Desk, so existing launch commands remain valid. Supported audit reports still work without a manifest; supported audit-report collections and prepared collections load together, with conflicting collection/item IDs rejected.

An existing selected file remains authoritative. Approvals update their own sections; manual edits and clearing the file survive restart. Do not delete the database to troubleshoot: it holds discussions, drafts, group choices, profiles, and processed flags. Removing an item from the input does not authorize deleting its saved selection or history.
