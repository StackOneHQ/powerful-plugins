# Issue types for real bugs

Give each real bug exactly one type: the one its fix addresses. Use these names in the report
so counts compare across runs.

| Issue type | Pattern in the code | Typical invariant or property |
|------------|---------------------|-------------------------------|
| Two writers racing | Two workers, requests or attempts read then write the same row, run or resource without a lock, a conditional update or a unique constraint; an old attempt keeps writing after a new one starts. | At most one active owner per run; a status never moves backwards. |
| Retry or redelivery repeats or loses work | A retry, redelivery or visibility timeout runs a side effect twice, or an acknowledgement before the work finishes drops it after a crash. | Each item's effect happens exactly once; every accepted item is eventually done or failed. |
| Startup, health check, shutdown or deploy ordering | Traffic or jobs accepted before dependencies are ready; health reports ready too early or stays ready while draining; shutdown stops a dependency before in-flight work ends; new code runs before its migration, or old code after it. | No request is served while a dependency is down; in-flight work finishes before its dependencies close. |
| Stale handle, read or timer | A cached read, captured reference or scheduled timer acts after the thing it refers to changed: a timeout fires on a run that already finished or restarted, a handle points at a reconnected client. | A timer only acts on the attempt that scheduled it; an action uses the current generation or version. |
| Resource never released | A slot, client, connection, lock or listener is acquired and an error, timeout or early return skips the release. | Slots in use never exceed the limit; every acquired resource is eventually released. |
| Failure recorded as the wrong state | An error path writes success, leaves the record in a running state forever, or overwrites a terminal state. | A failed attempt never ends in a success state; no record stays running after its worker is gone. |
| Partial multi-step failure loses items | A batch or multi-step operation fails partway and the items already taken out of one place are neither finished nor put back. | Items are conserved: every item is pending, in progress, done or in another terminal state the code defines (such as failed). |

When a trace fits two types, choose the one whose fix would also remove the other symptom, and
mention the second in the finding.
