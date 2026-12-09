# secret-key-management Specification

## Purpose

Define the operator contract for adding Ory Hydra `system` and `cookie` secret
keys via the `add-secret-key` action, including leadership enforcement, input
and readiness validation, duplicate-key idempotency, and prompt workload
reconfiguration across leader and follower units. Secret key addition must take
effect immediately when the workload is ready rather than waiting for periodic
status updates, especially when restoring keys for an existing encrypted
database. Key removal, scheduled rotation, and the `get-secret-keys` action are
outside this capability's scope.

## Requirements

### Requirement: Leader-only secret key addition

The `add-secret-key` action SHALL run only on the leader unit and SHALL validate
that the peer integration and Juju secrets are ready and that the supplied key
is a string of at least 16 characters before storing a `system` or `cookie` key.
Action logs and errors SHALL NOT include the secret key value. Enforcing
leadership up front is backward-compatible: non-leader calls already failed when
Juju rejected modifying application secrets, and now fail fast with a clear
message.

#### Scenario: Non-leader unit rejects the action

- **WHEN** an operator invokes `add-secret-key` on a non-leader unit
- **THEN** the action SHALL fail with a message stating it must be run from the
  leader unit
- **AND** no secret key SHALL be added

#### Scenario: Prerequisites are not ready

- **WHEN** an operator invokes `add-secret-key` on the leader unit before the
  peer integration or Juju secrets are ready
- **THEN** the action SHALL fail indicating which prerequisite is not ready
- **AND** no secret key SHALL be added

#### Scenario: Key is too short

- **WHEN** an operator invokes `add-secret-key` on the leader unit with a key
  shorter than 16 characters
- **THEN** the action SHALL fail with a validation error
- **AND** no secret key SHALL be added

### Requirement: Duplicate secret keys are not duplicated

When `add-secret-key` is given a key value already stored for that type, the
charm SHALL leave the stored secret entries and their existing priority order
unchanged, while still notifying follower units and reconfiguring the workload
when ready.

#### Scenario: Key already exists

- **WHEN** `add-secret-key` is invoked on the leader unit with a key value
  already present in the stored keys of that type
- **THEN** the stored secret SHALL NOT gain a duplicate entry and SHALL keep
  its existing key order
- **AND** follower notification and workload reconfiguration (when ready) SHALL
  still proceed

### Requirement: Workload picks up added keys promptly across all units

After storing a secret key, the leader unit SHALL reconfigure Hydra
synchronously when the workload is expected to run, and SHALL notify follower
units so ready followers reconfigure Hydra without waiting for `update-status`.
When the workload is not yet ready to run, the leader SHALL keep the stored
key, notify follower units, and log that reconfiguration is deferred.

#### Scenario: Leader reconfigures a ready workload

- **WHEN** `add-secret-key` is run on the leader unit with a valid `system` or
  `cookie` key while Hydra is expected to run
- **THEN** the key SHALL be stored in the application secret
- **AND** the leader unit SHALL reconfigure Hydra immediately with the new key
  in its configuration
- **AND** the action log SHALL confirm the key type without exposing the key
  value

#### Scenario: Ready follower unit reconfigures after leader adds a key

- **WHEN** the leader unit stores a new secret key via `add-secret-key` in a
  multi-unit deployment
- **THEN** each follower unit whose workload is ready SHALL be notified and
  reconfigure Hydra with the new key without waiting for `update-status`

#### Scenario: Workload is not ready to start yet

- **WHEN** `add-secret-key` is run on the leader unit before Hydra's runtime
  requirements are met or while a schema migration is pending
- **THEN** the key SHALL be stored and follower units SHALL still be notified
- **AND** the leader unit SHALL NOT attempt to start or reconfigure Hydra
- **AND** the action SHALL succeed and log that the service is not ready to
  reconfigure yet

#### Scenario: Workload reconfiguration fails

- **WHEN** `add-secret-key` stores the key on the leader unit and reconfiguring
  or restarting Hydra fails
- **THEN** follower units SHALL still have been notified
- **AND** the action SHALL fail reporting that the key was stored but
  reconfiguring the workload service failed
- **AND** the unit status SHALL report the failed service start according to
  `workload-service`
