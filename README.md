# dot-agents

Shared Codex instructions and skills for frontend design, code review, testing, and repository maintenance.

## Installation and syncing

Codex discovers [user skills](https://developers.openai.com/codex/skills/) in `~/.agents/skills`. Clone this repository once per OS user into an unused `~/.agents` directory.

```sh
git clone https://github.com/mkay1375/dot-agents.git ~/.agents
```

Codex reads [global instructions](https://developers.openai.com/codex/guides/agents-md/) from each Codex home. Link the shared file in each profile you use. Review and merge any existing instructions first. These commands leave existing files in place.

```sh
ln -s ~/.agents/AGENTS.md ~/.codex/AGENTS.md
ln -s ~/.agents/AGENTS.md ~/.chatgpt-business/codex/AGENTS.md
```

Keep optional `RTK.md` files, hooks, system skills, settings, and account data in their respective Codex homes. Remove duplicate copies of shared skills from each profile after checking for local changes.

Update all profiles with `git -C ~/.agents pull --ff-only`. Start a new session to pick up changed instructions.

The repository uses a `.gitignore` allowlist. When adding a skill, allow both its directory and its contents.

## Frontend design skill

[`skills/frontend-design/`](skills/frontend-design/) is an unmodified copy of Anthropic's [frontend-design skill](https://github.com/anthropics/skills/tree/main/skills/frontend-design) from the [`anthropics/skills`](https://github.com/anthropics/skills) repository.

- Copied upstream commit: [`2c5958ecac7cee2b583967a2c4981d0f4a75c579`](https://github.com/anthropics/skills/tree/2c5958ecac7cee2b583967a2c4981d0f4a75c579/skills/frontend-design).
- License: Apache 2.0, preserved in [`skills/frontend-design/LICENSE.txt`](skills/frontend-design/LICENSE.txt).
- Only this skill's folder is included, as ordinary tracked files.

### Updating from upstream

Start with a clean working tree. Run these commands in a shell with Git and rsync installed. They download upstream into a temporary directory and replace only the copied skill folder, including removal of files deleted upstream:

```sh
cd ~/.agents
upstream_dir=$(mktemp -d)
git clone --depth 1 --filter=blob:none --sparse https://github.com/anthropics/skills.git "$upstream_dir" &&
  git -C "$upstream_dir" sparse-checkout set skills/frontend-design &&
  rsync -a --delete "$upstream_dir/skills/frontend-design/" skills/frontend-design/ &&
  git -C "$upstream_dir" rev-parse HEAD
```

If the commands succeed, replace the copied upstream commit and its link above with the printed SHA. Preserve the upstream license and supporting files. Review `git diff` and `git status --short`, then commit and push the skill files and README together. You can then remove the temporary directory with `rm -rf "$upstream_dir"`.

Other machines checked out at `~/.agents` receive the updated skill with a normal `git pull --ff-only`.

## Review Desk skill

[`skills/review-desk/`](skills/review-desk/) turns user-provided material into a local review queue. Codex asks about the input and review goal, converts the material itself, and creates collection-specific summary and optional grouping prompts. The app supports discussion, editable drafts, selected results in one Markdown file, and processed status with automatic navigation to the next item. Inputs need no prescribed format; runtime data stays in the chosen workspace.

Existing audit-report workspaces, saved reviews, and selected files remain supported. See Review Desk for preparation, startup, and storage details.

## Report HTML skill

[`skills/report-html/`](skills/report-html/) renders reports, research findings, comparisons, and technical or analytical results as one self-contained HTML file. Reports open offline with embedded styles, scripts, data, and assets; the skill includes guidance for source references, responsive and print layouts, accessibility, and browser verification. Use `readable-html` instead for paginated books and manuscripts.
