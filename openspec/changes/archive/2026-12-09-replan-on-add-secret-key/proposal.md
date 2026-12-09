# Replan workload after add-secret-key

## Why

Adding a system or cookie secret key with the `add-secret-key` action updates an
application-owned Juju secret, which does not deliver `secret-changed` to units
of the owning application. Without an explicit reconfiguration, Hydra does not
pick up the new key until a later unrelated event such as `update-status`,
causing requests that depend on the key (such as serving JWKS after restoring
secrets, observed on Juju 4.0) to fail in the meantime.

## What Changes

- Require `add-secret-key` to run on the leader unit and document this in the
  action description. This is backward-compatible: modifying application secrets
  is already leader-only in Juju, so non-leader calls previously failed deeper
  in the hook and now fail fast with a clear message.
- Reconfigure Hydra synchronously on the leader when the service is expected to
  run, and fail the action clearly if reconfiguring the service fails.
- Notify follower units so ready followers pick up the new key and reconfigure
  Hydra promptly without waiting for `update-status`.
- When the service is not yet ready to run, store the key and notify followers
  while deferring the workload start to normal lifecycle reconciliation.
- Keep secret storage idempotent when given an already stored key (avoiding
  duplicate entries while preserving existing key order and still allowing
  reconfiguration on retry).

## Capabilities

### New Capabilities

- `secret-key-management`: Leader-gated secret key addition via
  `add-secret-key`, input and readiness validation, idempotent secret storage,
  and prompt workload reconfiguration across leader and follower units.

### Modified Capabilities

None. Existing `workload-service` and `sensitive-data-protection` requirements
remain unchanged (action logs only record the secret type, never the key value).

## Impact

- Code: `charmcraft.yaml` (action description change; requires maintainer review
  per governance rules), `src/charm.py`, `src/constants.py`, `src/secret.py`.
- Tests: `tests/unit/test_actions.py`, `tests/unit/test_secret.py`.
- No database migration, new external integration, or new dependency.

## Non-goals

- Modifying the `get-secret-keys` action or adding key removal.
- Triggering database migrations or OAuth client reconciliation from
  `add-secret-key`.
- Automatic scheduled key rotation or changing the priority of an existing key.

## Success Metrics

- After `add-secret-key` succeeds on a ready deployment, Hydra serves with the
  new key immediately without waiting for `update-status`.
- Ready follower units reconfigure with the new key promptly after the leader
  runs the action.
- Unit tests verify leader enforcement, validation, synchronous replanning,
  follower notification, deferred replanning, replan failure reporting, and
  duplicate-key idempotency.
