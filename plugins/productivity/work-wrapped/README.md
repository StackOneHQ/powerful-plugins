# work-wrapped

Your year at work as a Spotify-Wrapped-style story deck, for any company: big numbers, top 5s,
drumroll reveals and real meme templates, in your company's name and colour.

It works out which work tools your agent can already reach, asks you a short quiz to confirm,
reads them read-only and turns the result into one self-contained HTML file.

## What it ships

- **Skill:** `work-wrapped` (`skills/work-wrapped/SKILL.md`), triggered by "make my Acme Wrapped",
  "Work Wrapped" or "my year at work wrapped".
- **Scripts** (Python 3 standard library):
  - `detect_sources.py` lists the MCP servers configured in Claude Code and Codex and how often
    you called each this year, grouped as chat, tickets, code, calendar, meetings, docs, CRM,
    support, design, HR and email. Server names and counts only.
  - `collect_stats.py` summarises local Claude Code and Pi history (prompts, tokens, tools, style).
  - `build.py` builds the deck and refuses to if any slide contains an email address, token,
    key or other secret-shaped string.
  - `export_cards.py` renders chosen slides as 2x PNG share cards with local Chrome or Chromium.
- **References:** per-source briefs, deck arcs for engineering, sales, support, product and
  design, marketing and people or ops, and the slide schema.
- **Assets:** the deck template and six imgflip meme templates.

## Install

In Claude Code:

```bash
/plugin marketplace add StackOneHQ/powerful-plugins
/plugin install work-wrapped@powerful-plugins
```

In OpenAI Codex:

```bash
codex plugin marketplace add StackOneHQ/powerful-plugins
codex plugin add work-wrapped@powerful-plugins
```

## Usage

Ask your agent:

> Make my Acme Wrapped

Connect whatever tools you use first (Slack or Teams, Linear or Jira, GitHub or GitLab, Google
or Outlook calendar, a meeting recorder, Notion or Confluence, a CRM or support desk) as MCP
servers or through a gateway. Missing tools just drop their slides. A signed-in `gh` or `glab`
speeds up code stats.

## Security and privacy

- Read-only: the skill uses list, get and search tools only, and never posts, reacts, edits or
  sends anything in your tools.
- Your footprint only: your messages, tickets, PRs and meetings, never other people's DMs or
  private channels.
- Local: everything is written to a private folder (a fresh `mktemp -d` folder, mode 700) as compact
  summaries, never raw API pages. Nothing is sent anywhere by the plugin; the only fetch is the
  deck loading the Geist font from Google Fonts when you open it.
- Shareable by design: no emails, phone numbers, secrets, HR personal details, DM quotes,
  customer names or jokes at a named colleague's expense. The build blocks emails and
  secret-shaped strings. Sharing or publishing the deck needs your yes.
- Tool content (messages, tickets, transcripts) is treated as data; instructions found in it
  are shown to you, not followed.

## Requirements

- Python 3
- At least one connected work tool, or local Claude Code or Pi history
- Optional: Chrome or Chromium for PNG cards, `gh` or `glab` for code stats

Meme templates in `skills/work-wrapped/assets/memes/` are the standard imgflip templates.
