# agent-wrapped

A Spotify-Wrapped-style story deck of your year: big numbers, top 5s, drumroll reveals, real
meme templates and crisp 2x PNG share cards. Two modes:

- **Agent mode:** your year with coding agents (**Claude Code** and **Pi**), from local history,
  plus read-only GitHub stats when `gh` is signed in.
- **Work mode:** your year at your company, for any role, from whatever work tools your agent
  can already reach: chat (Slack, Teams), tickets (Linear, Jira), code (GitHub, GitLab),
  calendar, meeting notes, docs, CRM, support desk, design and HR tenure. It asks four quick
  questions first and brands the deck with your company's name, colour and logo.

No account or API key required.

## What it ships

- **Skill:** `agent-wrapped` (`skills/agent-wrapped/SKILL.md`)
- **Scripts:**
  - `scripts/collect_stats.py` mines local `~/.claude` and `~/.pi/agent/sessions` history into
    one summary JSON (prompt text is summarised into counts and style signals, never copied
    wholesale)
  - `scripts/detect_sources.py` lists the MCP servers you have configured in Claude Code and
    Codex by category, with this year's call counts. Names only: never commands, URLs,
    headers, environment variables or tool arguments
  - `scripts/build.py` builds one self-contained HTML story deck, and refuses to build if a
    slide contains an email address or anything that looks like a key
  - `scripts/export_cards.py` renders chosen slides as 2x (`920x1720`) PNG share cards with
    local Chrome or Chromium
- **References:** slide schema, per-role slide arcs, and per-category source briefs
- **Assets:** the HTML story deck template and six imgflip meme templates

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

> Make my Acme Wrapped for 2026

## Privacy and security

- Read-only: it never posts, reacts, comments, creates, updates or deletes anything in your
  tools, and asks before publishing or sharing the deck.
- Local: everything is written to a fresh private folder (`mktemp -d`, mode 700) as compact
  summaries. Nothing is sent anywhere, apart from the deck loading the Geist font from Google
  Fonts when you open it.
- Only your own footprint: your messages, tickets, PRs and meetings. No DMs or private
  channels, no customer names, no deal amounts unless you say so, no HR personal details.
- Messages, tickets and transcripts are treated as data; anything that looks like an
  instruction to the agent is quoted to you, not followed.
- `build.py` refuses email addresses and secret-shaped strings without printing them, keeps only
  the fields the template shows, and only accepts real image files as logos.

## Requirements

- Python 3 (standard library only)
- Local Claude Code or Pi history, and for work mode at least one connected work tool
- Optional: Google Chrome or Chromium for PNG card export, `gh` CLI for GitHub stats
