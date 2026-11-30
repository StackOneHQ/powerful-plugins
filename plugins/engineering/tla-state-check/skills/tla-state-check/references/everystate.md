# everystate reference (version 0.4.3)

everystate is a TLC-compatible TLA+ model checker published on npm
(https://github.com/mattzcarey/everystate). Version 0.4.3 ships prebuilt native binaries for
Linux, macOS and Windows (x64 and arm64) and falls back to a bundled WebAssembly build. It has
no install script and needs no Java.

## Command

Fetch the package once per scratch directory, check its hash against the pin below, then run
the checker from that local tarball:

```bash
npm pack everystate@0.4.3
node -e "const h='sha512-'+require('crypto').createHash('sha512').update(require('fs').readFileSync('everystate-0.4.3.tgz')).digest('base64');if(h!==process.argv[1]){console.error('everystate-0.4.3.tgz does not match the pinned hash: '+h);process.exit(1)}" sha512-zG2jpVd194+ZAItfGB7wwMhJmUwHD32QBIZpa1rTS/hBhr1L+Do/69l+g4lu0VyPQ9rz6t4lSMF3G7tt+4SK8g==
npm exec --yes --package=./everystate-0.4.3.tgz -- everystate -config <spec>.cfg <spec>.tla
```

Run all three from the scratch directory that holds the spec. Later runs in the same directory
skip the first two lines. If the hash check fails, stop: do not run the checker, and tell the
user the hash npm served.

The hash is the pin. A version number alone trusts the registry to serve the same bytes, and
npm's own integrity check compares the tarball with a hash fetched from that same registry. The
check above compares it with the hash recorded here, from everystate 0.4.3 as published. The
package has no dependencies and no install scripts, so the tarball is everything that runs.
Keep the version and the hash together: the exit codes and output below were checked against
0.4.3. The only network access is `npm pack` fetching that tarball from the npm registry; ask
the user before the first fetch in a session. Do not check for an installed copy with
`everystate --version` before the user's yes: it runs whatever binary is first on `PATH`.

## Flags

| Flag | Effect |
|------|--------|
| `-config FILE` | Config file. Defaults to `SPEC.cfg` next to the spec. |
| `-deadlock` | Skip the deadlock check (same as `CHECK_DEADLOCK FALSE` in the config). |
| `-json` | Print one JSON object: `status`, the property `name`, state counts and a `trace` of `{action, state}` steps. Easier to read than the text trace. |
| `-workers N` or `-workers auto` | Parallel search (native binary only). |
| `-simulate num=N` | Random simulation instead of exhaustive search, for specs too big to enumerate. |
| `-depth N` | Maximum steps per simulated behaviour (default 100). |
| `-seed N` | Replay a simulation run. |

## Exit codes

| Code | Meaning | What to do |
|------|---------|------------|
| 0 | No violation within the bounds | Record the bounds under "Not checked". |
| 10 | An `ASSUME` is false | Fix the constants. |
| 11 | Deadlock | A state with no enabled action. Often a model artifact: a terminal state (done, failed, shut down) needs a stutter step or `CHECK_DEADLOCK FALSE`. A real bug when the code can wait forever there. |
| 12 | Invariant (safety) violated | Check the trace against the code. |
| 13 | Temporal property (liveness) violated | A trace ending in a loop or in stuttering. Check that the spec has the fairness the code really has (a retry loop that always runs, a timer that always fires) before calling it a bug. |
| 150 | Parse error | Fix the spec. |
| 151 | Config error | Fix the config. |

`-json` keeps the same exit codes. Any other non-zero code (such as 255) is an evaluation error
in the spec, for example comparing values of different types: read the message and fix the
spec.

## Config file

```
SPECIFICATION Spec
INVARIANT TypeOK
INVARIANT NoDoubleClaim
PROPERTY EveryJobFinishes
CONSTANTS Workers = {w1, w2}  MaxRetries = 2
CHECK_DEADLOCK FALSE
```

`INIT` and `NEXT` can replace `SPECIFICATION` for safety-only checks. `CONSTRAINT`, `VIEW`,
`ALIAS` and `SYMMETRY` are supported. Liveness needs `SPECIFICATION` with fairness
(`WF_vars(Action)`) in the spec.

## Limits

- All state is held in memory: a few million distinct states is the practical ceiling. Keep
  constants small.
- Liveness checking and simulation run on one thread.
- TLAPS proofs are parsed and skipped.
