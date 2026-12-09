## 1. Secret Storage Idempotency

- [x] 1.1 Guard `HydraSecrets.add_secret_key` in `src/secret.py` against inserting a key value that already exists in the stored secret.
  - Unit tests: add `test_add_secret_key_skips_duplicate` in `tests/unit/test_secret.py`.

## 2. Workload Replanning Extraction

- [x] 2.1 Extract `_replan_workload()` from `_holistic_handler()` in `src/charm.py`, preserving config rendering, Pebble planning, and `_plan_failed` handling without altering `_holistic_handler()` post-replan steps.
  - Unit tests: verify existing `_holistic_handler` unit tests pass and `TestAddSecretKeyAction` exercises Pebble planning and error handling.

## 3. Action Leadership, Replanning, and Peer Notification

- [x] 3.1 Add `SECRETS_REVISION = "secrets_revision"` in `src/constants.py`, update `add-secret-key` description in `charmcraft.yaml` to require leadership, and update `_on_add_secret_key_action` in `src/charm.py` to fail on non-leader units, increment `self.peer_data[SECRETS_REVISION]` after storing the key, defer replan with an action log when `not self._service_is_expected()`, and call `_replan_workload()` failing the action if Pebble planning fails.
  - Unit tests: add `TestAddSecretKeyAction` in `tests/unit/test_actions.py` covering non-leader rejection, prerequisite and key-length validation, synchronous replan + `secrets_revision` bump + non-leaking action logs for `system` and `cookie` keys, duplicate-key action behavior, follower replan on `hydra_relation_changed`, Pebble plan failure (`ActionFailed` + `BlockedStatus` + revision bump), and deferred replan when the service is not expected.

## 4. Verification Suite

- [x] 4.1 Run unit tests (`uv run pytest tests/unit/test_actions.py tests/unit/test_secret.py`).
- [x] 4.2 Run OpenSpec strict validation (`npx --yes @fission-ai/openspec@latest validate --all --strict`).
- [x] 4.3 Integration coverage: `tests/integration/test_upgrade.py::TestHydraUpgrade::test_restore_secrets` exercises `add-secret-key` + immediate JWKS retrieval (executed in CI against Juju 4.0).

## 5. Documentation & Rollout

- [x] 5.1 Flag `charmcraft.yaml` action description change for maintainer review in PR #707 per governance rules. No rollout or data migration steps are required; existing deployments default `secrets_revision` to `0` on first use.

## Implementation Notes

- This OpenSpec change was added after the initial implementation commit (`55dbef8`) in response to the PR #707 OpenSpec drift report, documenting `secret-key-management` in user-facing product language while keeping internal mechanisms (`_replan_workload`, `secrets_revision`, `_plan_failed`) in `design.md`.
- Refined after OpenCode and independent `/review` feedback: clarified that duplicate-key handling is idempotent secret storage (still notifying followers and replanning on retry), corrected the backward-compatibility posture (non-leader calls already failed in Juju), expanded `design.md` alternatives/risks/scalability, and strengthened `TestAddSecretKeyAction` unit tests.
