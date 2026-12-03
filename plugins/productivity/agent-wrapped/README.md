# agent-wrapped

Your year in coding agents (**Claude Code** and **Pi**) as a Spotify-Wrapped-style story deck: big numbers, top 5s, drumroll reveals, real meme templates, and crisp 2x PNG share cards.

Everything runs 100% locally and read-only. No account or API key required.

## What it ships

- **Skill:** `agent-wrapped` (`skills/agent-wrapped/SKILL.md`)
- **Scripts:**
  - `scripts/collect_stats.py` — mines local `~/.claude` and `~/.pi/agent/sessions` history into a single summary JSON (prompt text is summarised into counts and style signals, never copied wholesale)
  - `scripts/build.py` — builds a single self-contained HTML story deck
  - `scripts/export_cards.py` — renders chosen slides as 2x (`920x1720`) PNG share cards via local Chrome/Chromium
- **Assets:** HTML story deck template, StackOne wordmark SVGs, and six imgflip meme templates

## Install

In Claude Code:

```bash
/plugin marketplace add StackOneHQ/powerful-plugins
/plugin install agent-wrapped@powerful-plugins
```

In OpenAI Codex:

```bash
codex plugin marketplace add StackOneHQ/powerful-plugins
codex plugin add agent-wrapped@powerful-plugins
```

In Pi: copy `skills/agent-wrapped/` into `~/.pi/agent/skills/agent-wrapped/`.

## Usage

Ask your agent:

> Make my Agent Wrapped

Optional enrichments when already available on your machine:
- **`gh` CLI** (signed in): adds pull requests opened, merged, reviewed, top repos, longest-open PR and fastest merge.
- **Any connected work MCP** (issue tracker, chat, calendar, meeting transcripts): adds read-only highlights if you ask for them. Missing sources simply drop their slides.

## Privacy

- Reads local session history and writes only to your chosen output folder.
- Never sends prompts, transcripts or stats over the network.
- Leaves out secrets, credentials, personal HR details, customer names and DM quotes.

## Requirements

- Python 3 (standard library only)
- Local `~/.claude` and/or `~/.pi/agent/sessions` history
- Optional: Google Chrome or Chromium for PNG card export, `gh` CLI for GitHub stats.
