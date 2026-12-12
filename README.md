# dot-agents

Personal instructions and reusable [Agent Skills](https://agentskills.io/) for coding assistants. The collection covers frontend design, testing, code review, repository maintenance, and writing reports.

## Compatibility

The table shows how each harness finds user-level skills and instructions with its default settings. The two lookups are independent. A harness can discover every skill here without reading [AGENTS.md](AGENTS.md).

| Harness | Discovers `~/.agents/skills/` automatically? | Global instructions |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | Yes | [`$CODEX_HOME/AGENTS.md`](https://developers.openai.com/codex/guides/agents-md/) (default `~/.codex/AGENTS.md`) |
| [OpenCode](https://opencode.ai/docs/skills/) | Yes | [`~/.config/opencode/AGENTS.md`](https://opencode.ai/docs/instructions/) |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | Yes | [`~/.gemini/GEMINI.md`](https://geminicli.com/docs/cli/gemini-md/) |
| [Claude Code](https://code.claude.com/docs/en/skills) | No. Link individual skills under `~/.claude/skills/`. | [`~/.claude/CLAUDE.md`](https://code.claude.com/docs/en/memory) |

Some workflows depend on specific tools. [Review Desk](skills/review-desk/) uses a signed-in Codex CLI for discussion and generation. [Working with UI](skills/working-with-ui/) defaults to the Codex internal browser. [Do E2E](skills/do-e2e/) and [Merge PRs](skills/merge-prs/) include Codex review steps. Check each skill’s `SKILL.md` before using it with another harness.

## Installation

Clone once per OS user. If `~/.agents` already contains files, review and merge them before installing.

```sh
git clone https://github.com/mkay1375/dot-agents.git ~/.agents
```

For harnesses with automatic discovery, this completes skill installation. For Claude Code, link the skills you want individually. For example, to install [Report HTML](skills/report-html/), run

```sh
mkdir -p ~/.claude/skills
ln -s ~/.agents/skills/report-html ~/.claude/skills/report-html
```

### Optional shared instructions

The shared [AGENTS.md](AGENTS.md) currently asks the assistant to read a neighboring `RTK.md` if present. To use it, choose the lines for your installed profiles below. Make sure each destination directory exists. If you already have an instructions file, merge the guidance manually to preserve your existing rules.

```sh
ln -s ~/.agents/AGENTS.md ~/.codex/AGENTS.md
ln -s ~/.agents/AGENTS.md ~/.chatgpt-business/codex/AGENTS.md
ln -s ~/.agents/AGENTS.md ~/.config/opencode/AGENTS.md
ln -s ~/.agents/AGENTS.md ~/.gemini/GEMINI.md
ln -s ~/.agents/AGENTS.md ~/.claude/CLAUDE.md
```

Keep optional `RTK.md` files, hooks, system skills, settings, and account data in their respective profile directories.

## Updates

Run `git -C ~/.agents pull --ff-only` to update the shared checkout. Start a new session to pick up changed instructions. If you merged instructions manually, review changes to `AGENTS.md` when you pull.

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

[`skills/review-desk/`](skills/review-desk/) turns user-provided material into a local review queue. The assistant prepares the material for review and creates prompts for summaries and optional grouping. The app supports discussion, editable drafts, selected results in one Markdown file, and processed status with automatic navigation to the next item. Inputs need no prescribed format; runtime data stays in the chosen workspace.

Existing audit-report workspaces, saved reviews, and selected files remain supported. See Review Desk for preparation, startup, and storage details.

## Report HTML skill

[`skills/report-html/`](skills/report-html/) renders reports, research findings, comparisons, and technical or analytical results as one self-contained HTML file. Reports open offline with embedded styles, scripts, data, and assets; the skill includes guidance for source references, responsive and print layouts, accessibility, and browser verification. Use `readable-html` instead for paginated books and manuscripts.
