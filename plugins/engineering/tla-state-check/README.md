# TLA+ State Check

Finds the state machines a codebase never drew, models each one in TLA+ in a scratch
directory, model checks them with [everystate](https://github.com/mattzcarey/everystate), and
checks every counterexample against the code at the commit under review. The report separates
real bugs from unverified traces and model mistakes.

## Installation

### Claude Code

```bash
/plugin marketplace add StackOneHQ/powerful-plugins
/plugin install tla-state-check@powerful-plugins
```

### OpenAI Codex

```bash
codex plugin marketplace add StackOneHQ/powerful-plugins
codex plugin add tla-state-check@powerful-plugins
```

The Codex manifest is generated from the Claude plugin source with
`python3 scripts/generate_codex_marketplace.py`.

## Skills

| Skill | Triggers when |
|-------|---------------|
| `tla-state-check` | You ask to find state machine bugs with TLA+, model check a service's state transitions, or look for races, lost retries, stale timers, leaked slots or shutdown ordering bugs in a job or status lifecycle. |

The plugin has no commands, agents or hooks.

## Usage

Ask in plain words, optionally naming a part of the codebase:

- "Find state machine bugs with TLA+ in the job runner."
- "Model check this service's state transitions."
- "Can two workers claim the same task here? Check it with TLA+."

The agent records the commit, finds status columns, state enums, lifecycles, retries, timers,
acquired resources and startup or shutdown ordering, writes one small spec per state machine,
and runs the checker. Each counterexample is checked against the code and classified as a real
bug, unverified (the repository cannot settle it) or a model artifact. Real bugs are grouped
into seven issue types: two writers racing, retry or redelivery repeating or losing work,
startup or shutdown ordering, stale handles or timers, resources never released, failures
recorded as the wrong state, and partial multi-step failures losing items.

The report gives counts per verdict and per issue type, then each finding with `file:line`,
the trace of events, the broken invariant and a one-line fix, and a list of what was not
checked.

## What it reads

- The source code, configuration and migrations of the repository you point it at.

## What it writes

- TLA+ specs, `.cfg` files, checker output and the report, in a scratch directory outside the
  repository: a fresh private directory made with `mktemp -d` under `${TMPDIR:-/tmp}`.

## What it never does

- Write or commit specs into the target repository.
- Open issues, branches or pull requests, unless you ask for that in the session.
- Send your code, specs, traces, transcripts or environment variables anywhere. The only
  network access is downloading the `everystate@0.4.3` tarball from a fixed npm registry URL,
  which the agent asks you about before the first run in a session. The download checks the
  tarball's sha512 against the hash pinned in the skill, writes nothing if it differs, and the
  agent then stops.
- Collect telemetry, run install hooks, or pipe a download into a shell.

## Requirements

- Claude Code v2.x+ or OpenAI Codex
- Node.js 18 or later with `npm`, and access to the npm registry

## Contributing

See [CONTRIBUTING.md](https://github.com/StackOneHQ/powerful-plugins/blob/main/CONTRIBUTING.md) for guidelines.
