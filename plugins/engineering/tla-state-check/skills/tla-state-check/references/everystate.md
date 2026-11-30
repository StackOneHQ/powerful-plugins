# everystate reference (version 0.4.3)

everystate is a TLC-compatible TLA+ model checker published on npm
(https://github.com/mattzcarey/everystate). Version 0.4.3 ships prebuilt native binaries for
Linux, macOS and Windows (x64 and arm64) and falls back to a bundled WebAssembly build. It has
no install script and needs no Java.

## Command

Two commands, both from the scratch directory that holds the spec. The first downloads the
0.4.3 tarball, hashes it in memory and, only if the hash matches the pin, writes it to a
`.part` file and renames that to `everystate-0.4.3.tgz`, so a failed write never leaves a
partial tarball under that name. The second runs the checker from that file:

```bash
node -e "const u='https://registry.npmjs.org/everystate/-/everystate-0.4.3.tgz',p='sha512-zG2jpVd194+ZAItfGB7wwMhJmUwHD32QBIZpa1rTS/hBhr1L+Do/69l+g4lu0VyPQ9rz6t4lSMF3G7tt+4SK8g==';fetch(u).then(r=>{if(r.ok){return r.arrayBuffer()}throw new Error('HTTP '+r.status+' from '+u)}).then(b=>{const d=Buffer.from(b),h='sha512-'+require('crypto').createHash('sha512').update(d).digest('base64');if(h===p){const f=require('fs');f.writeFileSync('everystate-0.4.3.tgz.part',d);f.renameSync('everystate-0.4.3.tgz.part','everystate-0.4.3.tgz')}else{console.error('Hash mismatch, nothing written: '+h);process.exit(1)}}).catch(e=>{console.error('Download or save failed: '+e.message);process.exit(1)})"
npm exec --yes --package=./everystate-0.4.3.tgz -- everystate -config <spec>.cfg <spec>.tla
```

If the first command exits non-zero, stop: do not run the checker, and tell the user what it
printed (a hash mismatch with the hash it got, or the download or save error). Run the first
command again before each checker run, even when the tarball is already there: `npm exec`
runs whatever the file holds at that moment, and the download is what checks it.

The hash is the pin. A version number alone trusts the registry to serve the same bytes, and
npm's own integrity check compares the tarball with a hash fetched from that same registry. This
command compares it with the hash recorded here, from everystate 0.4.3 as published, before
anything from the package is written to disk or run. It fetches a fixed registry URL rather than
using `npm pack`, which follows whatever tarball location the registry metadata names and can
run a `prepare` script from a git source before any check. The package has no dependencies and
no install scripts, so the tarball is everything that runs. The command has no `!`, so Windows
`cmd.exe` with delayed expansion leaves it intact. It needs Node.js 18 or later for `fetch`.
Keep the version and the hash together: the exit codes and output below were checked against
0.4.3. The only network access is that download from the npm registry; ask the user before the
first one in a session. Do not check for an installed copy with `everystate --version` before
the user's yes: it runs whatever binary is first on `PATH`.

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
