## Context

`Secrets` in `src/secret.py` stores Hydra's `system` and `cookie` keys in
application-owned Juju secrets (`self._model.app.add_secret`). In Juju,
updating an application-owned secret does not deliver `secret-changed` to units
of the owning application (observers receive `secret-changed`; owners receive
lifecycle events such as `secret-rotate`, `secret-expired`, or `secret-remove`).
Consequently, running `add-secret-key` stored the key in Juju without replanning
Hydra until a later unrelated hook such as `update-status`, which caused
`TestHydraUpgrade::test_restore_secrets` to hit HTTP `500` on
`/.well-known/jwks.json` on Juju 4.0.

## Goals / Non-Goals

**Goals:**

- Replan Hydra synchronously on the leader unit during `add-secret-key` when the
  workload is expected to run.
- Trigger ready follower units to replan promptly without waiting for
  `update-status`.
- Fail fast with a clear message when `add-secret-key` is invoked on a
  non-leader unit.
- Report Pebble replan failures cleanly from the action while keeping unit
  status consistent with `workload-service`.
- Avoid inserting duplicate entries in `HydraSecrets.add_secret_key` when given
  an already stored key.

**Non-Goals:**

- Running unrelated reconciliation steps (migrations, OAuth client garbage
  collection, OAuth client reconciliation) during `add-secret-key`.
- Changing `get-secret-keys`, adding key deletion, or promoting an existing key
  to primary encryption priority.

## Decisions

### D1: Extract `_replan_workload()` from `_holistic_handler()`

`_holistic_handler()` renders `ConfigFile.from_sources(...)` and calls
`self._pebble_service.plan(...)`, setting `self._plan_failed = True` on
`PebbleServiceError`. Extracting this block into `_replan_workload() -> bool`
lets `_on_add_secret_key_action` replan Hydra using the exact same configuration
rendering and error handling without triggering `_reconcile_migration`,
`_update_oauth_provider_info`, `_oauth_reconciler.garbage_collect`, or
`_reconcile_oauth_clients`.

Alternative considered: calling `_holistic_handler(event)` directly from the
action. Rejected because actions should not trigger unrelated migration or OAuth
client reconciliation side effects.

### D2: Enforce leadership up front in `_on_add_secret_key_action`

Modifying application-owned Juju secrets (`app.add_secret` /
`secret.set_content`) and writing to the peer relation's application databag are
both leader-only operations in Juju. Checking `self.unit.is_leader()` first
matches `reconcile-oauth-clients` and gives operators an actionable error rather
than a lower-level Juju permission failure.

Alternative considered: relying on Juju's error when `secret.set_content` runs
on a follower. Rejected because it produces an opaque model/permission error
instead of an actionable charm message.

### D3: Nudge follower units via `secrets_revision` in peer app data

Because Juju does not deliver `secret-changed` to units of the owning
application, the leader increments an integer counter `secrets_revision`
(`SECRETS_REVISION` in `src/constants.py`) in peer application data
(`self.peer_data[SECRETS_REVISION]`). Changing peer application data emits
`hydra_relation_changed` on follower units, which runs `_holistic_handler` and
replans Hydra with the refreshed Juju secret content.

```mermaid
sequenceDiagram
    participant Op as Operator
    participant L as Leader Unit
    participant S as Juju App Secret
    participant P as Peer App Databag
    participant F as Follower Unit

    Op->>L: juju run hydra/leader add-secret-key
    L->>S: add_secret_key(type, key)
    L->>P: secrets_revision += 1
    alt _service_is_expected()
        L->>L: _replan_workload()
    else not ready / migration pending
        L->>Op: log deferred replan
    end
    P-->>F: hydra_relation_changed
    F->>F: _holistic_handler() -> _replan_workload()
    F->>S: get_content(refresh=True)
```

Alternatives considered:
- **Relying on `update-status`.** Rejected: introduces up to a 5-minute delay
  before Hydra can decrypt data with the restored key.
- **Storing secret keys in peer data.** Rejected: violates the Juju Secrets
  Protocol (sensitive data must remain in Juju secrets).

### D4: Defer replan when `_service_is_expected()` is false

Before calling `_replan_workload()`, `_on_add_secret_key_action` checks
`self._service_is_expected()`. If a required integration is missing or a schema
migration is pending, the key is still stored and `secrets_revision` is still
incremented, and the action logs that the service is not ready to replan yet.
When `_service_is_expected()` is true and `_replan_workload()` returns `False`,
`self._plan_failed` is set and the action fails explicitly so the operator knows
replanning failed while `collect-unit-status` reports `blocked`.

Alternatives considered:
- **Failing the action when the service is not ready.** Rejected: operators may
  restore keys before completing all integrations or running migrations.
- **Ignoring `PebbleServiceError` in the action.** Rejected: the action would
  report success even though Hydra failed to reload the new key.

### D5: Skip duplicate keys in `HydraSecrets.add_secret_key`

Checking `if key in secrets.values(): return` before inserting a timestamped
key entry prevents duplicate entries if an operator or test re-runs
`add-secret-key` with an already stored key. Existing key names (and therefore
Hydra's reverse-sorted encryption priority) remain unchanged. The action still
increments `secrets_revision` and replans, so re-running the action can recover
from an earlier failed replan.

Alternatives considered:
- **Re-inserting with a newer timestamp to promote the key.** Rejected: silently
  changing primary encryption key priority on a retry is surprising and
  duplicates the secret entry.
- **Returning early from the action as a full no-op.** Rejected: re-running
  `add-secret-key` after a transient Pebble failure would not retry replanning.

## Risks / Trade-offs

- [Trade-off] **`secrets_revision` in peer app data (explicit exception to
  no-derived-state rule).** It stores only a monotonic notification integer, not
  secret material or derived workload state, solely to compensate for Juju not
  delivering `secret-changed` to owning application units.
- [Risk] **Transient multi-unit key mismatch and concurrent restarts.** Between
  the leader restarting with a new key and each follower processing
  `hydra_relation_changed`, units briefly serve with different key sets, and
  followers restart near-simultaneously. → **Mitigation:** key additions are
  infrequent operator actions; Hydra's `SECRETS_SYSTEM` list keeps old keys for
  decryption alongside the new key.

## Security, Performance, Scalability, Observability and Migration

- **Security:** Only the key type (`system` / `cookie`) is logged; key values
  remain in Juju secrets and never enter peer data, logs, or action output.
- **Performance:** One synchronous Pebble replan on the leader and one peer
  `hydra_relation_changed` hook per follower, per `add-secret-key` invocation.
- **Scalability:** Peer app-data change fans out `O(N)` relation-changed hooks
  across `N - 1` followers; acceptable for typical Hydra unit counts and rare
  key-management actions.
- **Observability:** Action logs distinguish immediate replan, deferred replan,
  and replan failure; replan failures set `_plan_failed` so `juju status`
  reflects `blocked` per `workload-service`.
- **Database / Data Migration:** None. `secrets_revision` defaults to `0` when
  absent (`PeerData.__getitem__` returns `{}` and the charm checks
  `type(rev) is int`), so upgrades and rollbacks need no manual step.
