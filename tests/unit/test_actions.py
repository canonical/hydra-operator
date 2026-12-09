# Copyright 2024 Canonical Ltd.
# See LICENSE file for licensing details.

import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yaml
from ops import BlockedStatus
from ops.testing import ActionFailed, Container, Context, PeerRelation, Relation, Secret, State
from pytest_mock import MockerFixture
from unit.conftest import create_state

from cli import OAuthClient
from constants import SECRETS_REVISION, SYSTEM_SECRET_LABEL
from exceptions import (
    ClientDoesNotExistError,
    CommandExecError,
    MigrationError,
    OAuthClientListingError,
    PebbleServiceError,
)
from integrations import DatabaseConfig


class TestRunMigrationAction:
    @pytest.fixture(autouse=True)
    def mocked_database_config(self, mocker: MockerFixture) -> DatabaseConfig:
        mocked = mocker.patch(
            "charm.DatabaseConfig.load",
            return_value=DatabaseConfig(migration_version="migration_version_0"),
        )
        return mocked.return_value

    @pytest.fixture
    def mocked_cli(self, mocker: MockerFixture) -> MagicMock:
        return mocker.patch("charm.CommandLine.migrate")

    def test_when_not_leader_unit(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        state = create_state(leader=False)
        with pytest.raises(
            ActionFailed, match="Only the leader unit can run the database migration"
        ):
            context.run(context.on.action("run-migration"), state)

        mocked_cli.assert_not_called()

    def test_when_container_not_connected(
        self,
        context: Context,
    ) -> None:
        state = create_state(leader=True, can_connect=False)
        with pytest.raises(ActionFailed, match="Container is not connected yet"):
            context.run(context.on.action("run-migration"), state)

    def test_when_peer_integration_not_exists(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        state = create_state(leader=True, relations=[])
        with pytest.raises(ActionFailed) as excinfo:
            context.run(context.on.action("run-migration"), state)

        assert "Peer integration is not ready yet" in excinfo.value.message
        mocked_cli.assert_not_called()

    def test_when_commandline_failed(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        mocked_cli: MagicMock,
    ) -> None:
        mocked_cli.side_effect = MigrationError("failed")
        state = create_state(leader=True, relations=[peer_relation_ready])

        with pytest.raises(ActionFailed) as excinfo:
            context.run(context.on.action("run-migration"), state)

        assert excinfo.value.message == "Database migration failed: failed"

    def test_when_workload_version_unknown(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        mocked_cli: MagicMock,
        mocker: MockerFixture,
    ) -> None:
        """An empty version must not be recorded: it would pass for a finished migration."""
        mocker.patch("charm.CommandLine.get_hydra_service_version", return_value=None)
        state = create_state(leader=True, relations=[peer_relation_ready])

        with pytest.raises(ActionFailed, match="Failed to get the workload version"):
            context.run(context.on.action("run-migration"), state)

        mocked_cli.assert_not_called()

    def test_when_action_succeeds(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        mocked_cli: MagicMock,
        hydra_workload_version: str,
    ) -> None:
        state = create_state(leader=True, relations=[peer_relation_ready])

        out = context.run(context.on.action("run-migration"), state)

        mocked_cli.assert_called_once()
        assert out.get_relation(peer_relation_ready.id).local_app_data[
            "migration_version_0"
        ] == json.dumps(hydra_workload_version)


class TestCreateOAuthClientAction:
    @pytest.fixture
    def mocked_cli(self, mocker: MockerFixture, mocked_oauth_client_config: dict) -> MagicMock:
        return mocker.patch(
            "charm.CommandLine.create_oauth_client",
            return_value=OAuthClient(**mocked_oauth_client_config),
        )

    def test_when_hydra_service_not_ready(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        state = create_state(hydra_is_running=False)
        with pytest.raises(
            ActionFailed,
            match="Service is not ready. Please re-run the action when the charm is active",
        ):
            context.run(
                context.on.action(
                    "create-oauth-client",
                    {
                        "redirect-uris": ["https://example.oidc.client/callback"],
                        "token-endpoint-auth-method": "client_secret_basic",
                    },
                ),
                state,
            )

        mocked_cli.assert_not_called()

    def test_when_commandline_failed(
        self,
        context: Context,
    ) -> None:
        with patch("charm.CommandLine.create_oauth_client", return_value=None):
            state = create_state()
            with pytest.raises(
                ActionFailed,
                match="Failed to create the OAuth client. Please check the juju logs",
            ):
                context.run(
                    context.on.action(
                        "create-oauth-client",
                        {
                            "redirect-uris": ["https://example.oidc.client/callback"],
                            "token-endpoint-auth-method": "client_secret_basic",
                        },
                    ),
                    state,
                )

    def test_when_action_succeeds(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        redirect_uris = ["https://example.oidc.client/callback"]
        state = create_state()
        context.run(
            context.on.action(
                "create-oauth-client",
                {
                    "redirect-uris": redirect_uris,
                    "token-endpoint-auth-method": "client_secret_basic",
                },
            ),
            state,
        )

        mocked_cli.assert_called_once()
        assert context.action_results
        assert context.action_results["redirect-uris"] == redirect_uris


class TestGetOAuthClientInfoAction:
    @pytest.fixture
    def mocked_cli(self, mocker: MockerFixture, mocked_oauth_client_config: dict) -> MagicMock:
        return mocker.patch(
            "charm.CommandLine.get_oauth_client",
            return_value=OAuthClient(**mocked_oauth_client_config),
        )

    def test_when_hydra_service_not_ready(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        state = create_state(hydra_is_running=False)
        with pytest.raises(
            ActionFailed,
            match="Service is not ready. Please re-run the action when the charm is active",
        ):
            context.run(
                context.on.action("get-oauth-client-info", {"client-id": "client_id"}), state
            )
        mocked_cli.assert_not_called()

    def test_when_commandline_failed(
        self,
        context: Context,
    ) -> None:
        with patch("charm.CommandLine.get_oauth_client", return_value=None):
            state = create_state()
            with pytest.raises(
                ActionFailed, match="Failed to get the OAuth client. Please check the juju logs"
            ):
                context.run(
                    context.on.action("get-oauth-client-info", {"client-id": "client_id"}), state
                )

    @pytest.mark.parametrize(
        "action",
        ["get-oauth-client-info", "update-oauth-client", "delete-oauth-client"],
    )
    def test_when_client_does_not_exist(
        self,
        context: Context,
        action: str,
    ) -> None:
        """A client Hydra does not have gets a precise message, not a pointer to the logs."""
        with patch("charm.CommandLine.get_oauth_client", side_effect=ClientDoesNotExistError):
            state = create_state()
            with pytest.raises(ActionFailed, match="The OAuth client client_id does not exist"):
                context.run(context.on.action(action, {"client-id": "client_id"}), state)

    def test_when_action_succeeds(
        self,
        context: Context,
        mocked_cli: MagicMock,
        mocked_oauth_client_config: dict,
    ) -> None:
        state = create_state()
        context.run(context.on.action("get-oauth-client-info", {"client-id": "client_id"}), state)
        mocked_cli.assert_called_once()
        expected = OAuthClient(**mocked_oauth_client_config).model_dump(
            by_alias=True, exclude_none=True
        )
        assert context.action_results == expected


class TestUpdateOAuthClientAction:
    @pytest.fixture(autouse=True)
    def mocked_oauth_client(
        self, mocker: MockerFixture, mocked_oauth_client_config: dict
    ) -> MagicMock:
        return mocker.patch(
            "charm.CommandLine.get_oauth_client",
            return_value=OAuthClient(
                **mocked_oauth_client_config,
                **{"client-id": "client_id"},
            ),
        )

    @pytest.fixture
    def mocked_cli(self, mocker: MockerFixture, mocked_oauth_client_config: dict) -> MagicMock:
        return mocker.patch(
            "charm.CommandLine.update_oauth_client",
            return_value=OAuthClient(**mocked_oauth_client_config),
        )

    def test_when_hydra_service_not_ready(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        state = create_state(hydra_is_running=False)
        with pytest.raises(
            ActionFailed,
            match="Service is not ready. Please re-run the action when the charm is active",
        ):
            context.run(
                context.on.action("update-oauth-client", {"client-id": "client_id"}), state
            )
        mocked_cli.assert_not_called()

    def test_when_oauth_client_not_exists(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        with patch("charm.CommandLine.get_oauth_client", return_value=None):
            state = create_state()
            with pytest.raises(ActionFailed, match="Failed to get the OAuth client"):
                context.run(
                    context.on.action("update-oauth-client", {"client-id": "client_id"}), state
                )

        mocked_cli.assert_not_called()

    def test_when_oauth_client_managed_by_integration(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        with patch(
            "charm.CommandLine.get_oauth_client",
            return_value=OAuthClient(metadata={"integration-id": "id"}),
        ):
            state = create_state()
            with pytest.raises(
                ActionFailed,
                match="Cannot update the OAuth client client_id because it's managed by an `oauth` integration",
            ):
                context.run(
                    context.on.action("update-oauth-client", {"client-id": "client_id"}), state
                )

        mocked_cli.assert_not_called()

    def test_when_commandline_failed(
        self,
        context: Context,
    ) -> None:
        with patch("charm.CommandLine.update_oauth_client", return_value=None):
            state = create_state()
            with pytest.raises(
                ActionFailed,
                match="Failed to update the OAuth client client_id. Please check the juju logs",
            ):
                context.run(
                    context.on.action("update-oauth-client", {"client-id": "client_id"}), state
                )

    def test_when_action_succeeds(
        self,
        context: Context,
        mocked_cli: MagicMock,
        mocked_oauth_client_config: dict,
    ) -> None:
        state = create_state()
        context.run(
            context.on.action(
                "update-oauth-client",
                {
                    "client-id": "client_id",
                    "redirect-uris": ["https://example.ory.com"],
                    "contacts": ["test@canonical.com", "me@me.com"],
                    "client-uri": "https://example.com",
                    "metadata": "foo=bar bar=foo",
                    "name": "test-client",
                },
            ),
            state,
        )

        mocked_cli.assert_called_once()
        action_call_arg: OAuthClient = mocked_cli.call_args[0][0]
        assert action_call_arg.redirect_uris == ["https://example.ory.com"]
        assert action_call_arg.contacts == ["test@canonical.com", "me@me.com"]
        assert action_call_arg.client_uri == "https://example.com"
        assert action_call_arg.metadata == {"foo": "bar", "bar": "foo"}
        assert action_call_arg.name == "test-client"

        assert context.action_results == OAuthClient(**mocked_oauth_client_config).model_dump(
            by_alias=True, exclude_none=True
        )


class TestDeleteOAuthClientAction:
    @pytest.fixture(autouse=True)
    def mocked_oauth_client(
        self, mocker: MockerFixture, mocked_oauth_client_config: dict
    ) -> MagicMock:
        return mocker.patch(
            "charm.CommandLine.get_oauth_client",
            return_value=OAuthClient(
                **mocked_oauth_client_config,
                **{"client-id": "client_id"},
            ),
        )

    @pytest.fixture
    def mocked_cli(self, mocker: MockerFixture) -> MagicMock:
        return mocker.patch("charm.CommandLine.delete_oauth_client", return_value="client_id")

    def test_when_hydra_service_not_ready(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        state = create_state(hydra_is_running=False)
        with pytest.raises(ActionFailed) as excinfo:
            context.run(
                context.on.action("delete-oauth-client", {"client-id": "client_id"}), state
            )
        assert (
            "Service is not ready. Please re-run the action when the charm is active"
            in excinfo.value.message
        )
        mocked_cli.assert_not_called()

    def test_when_oauth_client_not_exists(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        with patch("charm.CommandLine.get_oauth_client", return_value=None):
            state = create_state()
            with pytest.raises(ActionFailed) as excinfo:
                context.run(
                    context.on.action("delete-oauth-client", {"client-id": "client_id"}), state
                )
            assert "Failed to get the OAuth client" in excinfo.value.message

        mocked_cli.assert_not_called()

    def test_when_oauth_client_managed_by_integration(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        with patch(
            "charm.CommandLine.get_oauth_client",
            return_value=OAuthClient(metadata={"integration-id": "id"}),
        ):
            state = create_state()
            with pytest.raises(ActionFailed) as excinfo:
                context.run(
                    context.on.action("delete-oauth-client", {"client-id": "client_id"}), state
                )
            assert (
                "Cannot delete the OAuth client client_id because it's managed by an `oauth` integration"
                in excinfo.value.message
            )

        mocked_cli.assert_not_called()

    def test_when_commandline_failed(
        self,
        context: Context,
    ) -> None:
        with patch("charm.CommandLine.delete_oauth_client", return_value=None):
            state = create_state()
            with pytest.raises(ActionFailed) as excinfo:
                context.run(
                    context.on.action("delete-oauth-client", {"client-id": "client_id"}), state
                )
            assert (
                "Failed to delete the OAuth client client_id. Please check the juju logs"
                in excinfo.value.message
            )

    def test_when_action_succeeds(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        state = create_state()
        context.run(context.on.action("delete-oauth-client", {"client-id": "client_id"}), state)

        mocked_cli.assert_called_once_with("client_id")
        assert context.action_results == {"client-id": "client_id"}


class TestListOAuthClientsAction:
    def test_action_metadata_defaults(self) -> None:
        manifest = Path(__file__).parents[2] / "charmcraft.yaml"
        action = yaml.safe_load(manifest.read_text(encoding="utf-8"))["actions"][
            "list-oauth-clients"
        ]
        params = action["params"]

        assert params["page-size"]["type"] == "integer"
        assert params["page-size"]["default"] == 100
        assert params["page-token"]["type"] == "string"
        assert params["page-token"]["default"] == ""
        assert params["export"]["type"] == "string"
        assert "default" not in params["export"]
        assert "json" in params["export"]["description"]
        assert action.get("required", []) == []

    @pytest.mark.parametrize("use_named_fixture", [False, True])
    def test_default_listing_uses_shared_paginated_fixture(
        self,
        context: Context,
        container: Container,
        mocked_oauth_client: dict,
        use_named_fixture: bool,
    ) -> None:
        state = create_state(containers=[container]) if use_named_fixture else create_state()
        context.run(context.on.action("list-oauth-clients"), state)

        assert context.action_results is not None
        clients = json.loads(context.action_results["clients"])
        assert [client["client-id"] for client in clients] == [mocked_oauth_client["client_id"]]
        assert clients[0]["redirect-uris"] == mocked_oauth_client["redirect_uris"]
        assert "client-secret" not in clients[0]
        assert "client_secret" not in clients[0]
        assert "next-page-token" not in context.action_results

    @pytest.fixture
    def listing(self, mocker: MockerFixture) -> MagicMock:
        service = mocker.patch("charm.OAuthClientRetriever")
        service.return_value.run.return_value = {"clients": "[]"}
        return service

    def test_delegates_default_listing(self, context: Context, listing: MagicMock) -> None:
        context.run(context.on.action("list-oauth-clients"), create_state())

        listing.assert_called_once()
        assert listing.call_args.args[2] == "hydra/0"
        listing.return_value.run.assert_called_once_with({})
        assert context.action_results == {"clients": "[]"}

    def test_when_hydra_service_not_ready(self, context: Context, listing: MagicMock) -> None:
        with pytest.raises(ActionFailed, match="Service is not ready"):
            context.run(
                context.on.action("list-oauth-clients"), create_state(hydra_is_running=False)
            )
        listing.assert_not_called()

    def test_when_commandline_failed(self, context: Context, listing: MagicMock) -> None:
        listing.return_value.run.side_effect = OAuthClientListingError(
            "Failed to list OAuth clients"
        )
        with pytest.raises(ActionFailed, match="Failed to list OAuth clients"):
            context.run(context.on.action("list-oauth-clients"), create_state())
        assert not context.action_results

    def test_continuation_is_forwarded(self, context: Context, listing: MagicMock) -> None:
        results = {"clients": "[]", "next-page-token": "following"}
        listing.return_value.run.return_value = results
        params = {"page-size": 5, "page-token": "opaque"}

        context.run(context.on.action("list-oauth-clients", params), create_state())

        listing.return_value.run.assert_called_once_with(params)
        assert context.action_results == results
        assert context.action_results is not None
        assert "is-last-page" not in context.action_results

    def test_export_returns_only_metadata(self, context: Context, listing: MagicMock) -> None:
        results = {
            "export-path": "/charm/oauth-client-exports/oauth-clients.json",
            "export-unit": "hydra/0",
            "export-container": "charm",
            "client-count": 101,
        }
        listing.return_value.run.return_value = results

        context.run(context.on.action("list-oauth-clients", {"export": "json"}), create_state())

        listing.return_value.run.assert_called_once_with({"export": "json"})
        assert context.action_results == results

    def test_transport_failure_is_actionable(
        self, context: Context, listing: MagicMock, mocker: MockerFixture
    ) -> None:
        mocker.patch("charm.ActionEvent.set_results", side_effect=OSError("sensitive payload"))

        with pytest.raises(ActionFailed, match="smaller page-size or export=json") as error:
            context.run(context.on.action("list-oauth-clients"), create_state())

        assert "sensitive payload" not in error.value.message

    @pytest.mark.parametrize(
        "params",
        [
            {"page-size": 0},
            {"page-size": -1},
            {"export": ""},
            {"export": "true"},
            {"export": "yaml"},
            {"export": "json", "page-token": "next"},
        ],
    )
    def test_invalid_input_does_not_fetch_clients(
        self, context: Context, mocker: MockerFixture, params: dict[str, object]
    ) -> None:
        fetch = mocker.patch("charm.CommandLine.list_oauth_clients")
        with pytest.raises(ActionFailed):
            context.run(context.on.action("list-oauth-clients", params), create_state())
        fetch.assert_not_called()


class TestRevokeOAuthClientAccessTokenAction:
    @pytest.fixture
    def mocked_cli(self, mocker: MockerFixture) -> MagicMock:
        return mocker.patch(
            "charm.CommandLine.delete_oauth_client_access_tokens",
            return_value="client_id",
        )

    def test_when_hydra_service_not_ready(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        state = create_state(hydra_is_running=False)
        with pytest.raises(ActionFailed) as excinfo:
            context.run(
                context.on.action("revoke-oauth-client-access-tokens", {"client-id": "client_id"}),
                state,
            )
        assert (
            "Service is not ready. Please re-run the action when the charm is active"
            in excinfo.value.message
        )
        mocked_cli.assert_not_called()

    def test_when_commandline_failed(
        self,
        context: Context,
    ) -> None:
        with patch("charm.CommandLine.delete_oauth_client_access_tokens", return_value=None):
            state = create_state()
            with pytest.raises(ActionFailed) as excinfo:
                context.run(
                    context.on.action(
                        "revoke-oauth-client-access-tokens", {"client-id": "client_id"}
                    ),
                    state,
                )
            assert (
                "Failed to revoke the access tokens of the OAuth client client_id. Please check juju logs"
                in excinfo.value.message
            )

    def test_when_action_succeeds(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        state = create_state()
        context.run(
            context.on.action("revoke-oauth-client-access-tokens", {"client-id": "client_id"}),
            state,
        )

        mocked_cli.assert_called_once_with("client_id")


class TestRotateKeyAction:
    @pytest.fixture
    def mocked_cli(self, mocker: MockerFixture) -> MagicMock:
        return mocker.patch(
            "charm.CommandLine.create_jwk",
            return_value="key_id",
        )

    def test_when_hydra_service_not_ready(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        state = create_state(hydra_is_running=False)
        with pytest.raises(ActionFailed) as excinfo:
            context.run(context.on.action("rotate-key", {"algorithm": "RS256"}), state)
        assert (
            "Service is not ready. Please re-run the action when the charm is active"
            in excinfo.value.message
        )
        mocked_cli.assert_not_called()

    def test_when_commandline_failed(
        self,
        context: Context,
    ) -> None:
        with patch("charm.CommandLine.create_jwk", return_value=None):
            state = create_state()
            with pytest.raises(ActionFailed) as excinfo:
                context.run(context.on.action("rotate-key", {"algorithm": "RS256"}), state)
            assert "Failed to rotate the JWK. Please check the juju logs" in excinfo.value.message

    def test_when_action_succeeds(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        state = create_state()
        context.run(context.on.action("rotate-key", {"algorithm": "RS256"}), state)

        mocked_cli.assert_called_once_with(algorithm="RS256")


class TestReconcileOauthClientsAction:
    @pytest.fixture
    def mocked_cli(self, mocker: MockerFixture) -> MagicMock:
        return mocker.patch(
            "charm.CommandLine.delete_oauth_client",
            return_value="client_id",
        )

    def test_when_not_leader(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        state = create_state(leader=False)
        with pytest.raises(ActionFailed) as excinfo:
            context.run(context.on.action("reconcile-oauth-clients"), state)
        assert "You need to run this action from the leader unit" in excinfo.value.message
        mocked_cli.assert_not_called()

    def test_when_hydra_service_not_ready(
        self,
        context: Context,
        mocked_cli: MagicMock,
    ) -> None:
        state = create_state(leader=True, hydra_is_running=False)
        with pytest.raises(ActionFailed) as excinfo:
            context.run(context.on.action("reconcile-oauth-clients"), state)
        assert (
            "Service is not ready. Please re-run the action when the charm is active"
            in excinfo.value.message
        )
        mocked_cli.assert_not_called()

    def test_when_commandline_failed(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
    ) -> None:
        data = {
            "oauth_1": json.dumps({"client_id": "client_1"}),
        }

        with patch(
            "charm.CommandLine.delete_oauth_client",
            side_effect=CommandExecError([], 1, "", "error"),
        ):
            state = create_state(
                leader=True,
                relations=[replace(peer_relation_ready, local_app_data=data)],
            )
            # Action should NOT fail, it logs error and continues
            context.run(context.on.action("reconcile-oauth-clients"), state)

    def test_when_action_succeeds(
        self,
        context: Context,
        mocked_cli: MagicMock,
        peer_relation_ready: PeerRelation,
    ) -> None:
        data = {
            "oauth_1": json.dumps({"client_id": "client_id"}),
            "oauth_2": json.dumps({"client_id": "client_id"}),
            "oauth_3": json.dumps({"client_id": "client_id"}),
        }
        state = create_state(
            leader=True,
            relations=[replace(peer_relation_ready, local_app_data=data)],
        )

        context.run(context.on.action("reconcile-oauth-clients"), state)

        assert mocked_cli.call_count == 3

    def test_action_reconciles_active_integrations(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        public_route_relation_ready: Relation,
        oauth_relation_ready: Relation,
    ) -> None:
        state = create_state(
            leader=True,
            relations=[peer_relation_ready, public_route_relation_ready, oauth_relation_ready],
        )

        with (
            patch(
                "charm.CommandLine.create_oauth_client",
                return_value=OAuthClient(client_id="client_id", client_secret="client_secret"),
            ) as create_oauth_client,
            patch("charm.OAuthProvider.set_client_credentials_in_relation_data"),
        ):
            context.run(context.on.action("reconcile-oauth-clients"), state)

        create_oauth_client.assert_called_once()

    def test_action_reapplies_clients_whose_fingerprint_is_unchanged(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        public_route_relation_ready: Relation,
        oauth_relation_ready: Relation,
    ) -> None:
        """The action is the documented repair tool, so it must not trust the peer record."""
        create_state_relations = [
            public_route_relation_ready,
            replace(
                peer_relation_ready,
                local_app_data={
                    **peer_relation_ready.local_app_data,
                    f"oauth_{oauth_relation_ready.id}": json.dumps({"client_id": "client_id"}),
                },
            ),
            oauth_relation_ready,
        ]
        state = create_state(leader=True, relations=create_state_relations)

        # Converge first so the recorded fingerprint matches the requirer data exactly.
        with patch(
            "charm.CommandLine.update_oauth_client",
            return_value=OAuthClient(client_id="client_id"),
        ):
            state = context.run(context.on.action("reconcile-oauth-clients"), state)

        with patch(
            "charm.CommandLine.update_oauth_client",
            return_value=OAuthClient(client_id="client_id"),
        ) as update_oauth_client:
            context.run(context.on.action("reconcile-oauth-clients"), state)

        update_oauth_client.assert_called_once()

    def test_when_reconciliation_fails(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        public_route_relation_ready: Relation,
        oauth_relation_ready: Relation,
    ) -> None:
        """The documented repair tool must not report success when it repaired nothing."""
        state = create_state(
            leader=True,
            relations=[peer_relation_ready, public_route_relation_ready, oauth_relation_ready],
        )

        with patch("charm.CommandLine.create_oauth_client", return_value=None):
            with pytest.raises(ActionFailed) as excinfo:
                context.run(context.on.action("reconcile-oauth-clients"), state)

        assert "Failed to reconcile the oauth integrations" in excinfo.value.message

    def test_when_peer_integration_missing(
        self,
        context: Context,
        mocked_cli: MagicMock,
        oauth_relation_ready: Relation,
    ) -> None:
        """Without a peer integration nothing can be recorded, so nothing was reconciled."""
        state = create_state(leader=True, relations=[oauth_relation_ready])

        with pytest.raises(ActionFailed) as excinfo:
            context.run(context.on.action("reconcile-oauth-clients"), state)

        assert "Peer integration is not ready yet" in excinfo.value.message
        mocked_cli.assert_not_called()

    def test_when_public_route_not_ready(
        self,
        context: Context,
        mocked_cli: MagicMock,
        peer_relation_ready: PeerRelation,
        oauth_relation_ready: Relation,
    ) -> None:
        """Credentials must not be published into a databag that carries no provider info."""
        state = create_state(leader=True, relations=[peer_relation_ready, oauth_relation_ready])

        with pytest.raises(ActionFailed) as excinfo:
            context.run(context.on.action("reconcile-oauth-clients"), state)

        assert "Public route is not ready" in excinfo.value.message
        mocked_cli.assert_not_called()

    def test_action_publishes_provider_info_before_credentials(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        public_route_relation_ready: Relation,
        oauth_relation_ready: Relation,
    ) -> None:
        """Credentials in a databag with no provider info fail the schema on the next hook."""
        state = create_state(
            leader=True,
            relations=[peer_relation_ready, public_route_relation_ready, oauth_relation_ready],
        )

        calls = []
        with (
            patch(
                "charm.OAuthProvider.set_provider_info_in_relation_data",
                side_effect=lambda **_: calls.append("provider_info"),
            ),
            patch(
                "charm.CommandLine.create_oauth_client",
                return_value=OAuthClient(client_id="client_id", client_secret="client_secret"),
            ),
            patch(
                "charm.OAuthProvider.set_client_credentials_in_relation_data",
                side_effect=lambda *_: calls.append("credentials"),
            ),
        ):
            context.run(context.on.action("reconcile-oauth-clients"), state)

        assert calls == ["provider_info", "credentials"]


class TestAddSecretKeyAction:
    def test_when_not_leader(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        hydra_secrets: list,
        mocker: MockerFixture,
    ) -> None:
        mocked_add = mocker.patch("charm.HydraSecrets.add_secret_key")
        state = create_state(
            leader=False,
            secrets=hydra_secrets,
            relations=[peer_relation_ready],
        )
        with pytest.raises(ActionFailed, match="This action must be run from the leader unit"):
            context.run(
                context.on.action("add-secret-key", {"type": "system", "key": "x" * 16}),
                state,
            )
        mocked_add.assert_not_called()

    @pytest.mark.parametrize("secret_type", ["system", "cookie"])
    def test_replans_workload_and_nudges_peers(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        db_relation_ready: Relation,
        public_route_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        hydra_secrets: list,
        secret_type: str,
        mocker: MockerFixture,
    ) -> None:
        state = create_state(
            leader=True,
            secrets=hydra_secrets,
            relations=[
                peer_relation_ready,
                db_relation_ready,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )
        mocker.patch(
            "charm.HydraCharm.migration_needed",
            new_callable=mocker.PropertyMock,
            return_value=False,
        )
        mocked_plan = mocker.patch("charm.PebbleService.plan")

        out = context.run(
            context.on.action(
                "add-secret-key",
                {"type": secret_type, "key": "added-secret-key-16"},
            ),
            state,
        )

        mocked_plan.assert_called_once()
        config_file = mocked_plan.call_args[0][1]
        assert "added-secret-key-16" in config_file.content
        peer_rel = out.get_relation(peer_relation_ready.id)
        assert json.loads(peer_rel.local_app_data[SECRETS_REVISION]) == 1
        assert any(
            f"Successfully set the `{secret_type}` key" in log for log in context.action_logs
        )
        assert all("added-secret-key-16" not in log for log in context.action_logs)

    def test_when_peer_integration_not_ready(
        self,
        context: Context,
        hydra_secrets: list,
        mocker: MockerFixture,
    ) -> None:
        mocked_add = mocker.patch("charm.HydraSecrets.add_secret_key")
        state = create_state(leader=True, secrets=hydra_secrets, relations=[])
        with pytest.raises(ActionFailed, match="Peer integration is not ready yet"):
            context.run(
                context.on.action("add-secret-key", {"type": "system", "key": "x" * 16}),
                state,
            )
        mocked_add.assert_not_called()

    def test_when_secrets_not_ready(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        mocker: MockerFixture,
    ) -> None:
        mocked_add = mocker.patch("charm.HydraSecrets.add_secret_key")
        state = create_state(leader=True, secrets=[], relations=[peer_relation_ready])
        with pytest.raises(ActionFailed, match="Juju secrets are not ready yet"):
            context.run(
                context.on.action("add-secret-key", {"type": "system", "key": "x" * 16}),
                state,
            )
        mocked_add.assert_not_called()

    def test_when_key_too_short(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        hydra_secrets: list,
        mocker: MockerFixture,
    ) -> None:
        mocked_add = mocker.patch("charm.HydraSecrets.add_secret_key")
        state = create_state(
            leader=True,
            secrets=hydra_secrets,
            relations=[peer_relation_ready],
        )
        with pytest.raises(ActionFailed, match=">16 characters"):
            context.run(
                context.on.action("add-secret-key", {"type": "system", "key": "short-key"}),
                state,
            )
        mocked_add.assert_not_called()

    def test_duplicate_key_keeps_secret_unchanged_and_replans(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        db_relation_ready: Relation,
        public_route_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        hydra_secrets: list,
        mocker: MockerFixture,
    ) -> None:
        older_key = "older-secret-key-16"
        newer_key = "newer-secret-key-16"
        existing_content = {
            "system-secret-0": older_key,
            "system-secret-1": newer_key,
        }
        secrets = [
            Secret(tracked_content=existing_content, owner="app", label=SYSTEM_SECRET_LABEL)
            if s.label == SYSTEM_SECRET_LABEL
            else s
            for s in hydra_secrets
        ]
        state = create_state(
            leader=True,
            secrets=secrets,
            relations=[
                peer_relation_ready,
                db_relation_ready,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )
        mocker.patch(
            "charm.HydraCharm.migration_needed",
            new_callable=mocker.PropertyMock,
            return_value=False,
        )
        mocked_plan = mocker.patch("charm.PebbleService.plan")

        out = context.run(
            context.on.action("add-secret-key", {"type": "system", "key": older_key}),
            state,
        )

        mocked_plan.assert_called_once()
        peer_rel = out.get_relation(peer_relation_ready.id)
        assert json.loads(peer_rel.local_app_data[SECRETS_REVISION]) == 1
        assert out.get_secret(label=SYSTEM_SECRET_LABEL).latest_content == existing_content
        config_file = mocked_plan.call_args[0][1]
        assert config_file.content.index(newer_key) < config_file.content.index(older_key)

    def test_non_leader_replans_on_peer_relation_changed(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        db_relation_ready: Relation,
        public_route_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        hydra_secrets: list,
        mocker: MockerFixture,
    ) -> None:
        peer_rel = replace(
            peer_relation_ready,
            local_app_data={
                **peer_relation_ready.local_app_data,
                SECRETS_REVISION: json.dumps(1),
            },
            peers_data={1: {}},
        )
        state = create_state(
            leader=False,
            secrets=hydra_secrets,
            relations=[
                peer_rel,
                db_relation_ready,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )
        mocker.patch(
            "charm.HydraCharm.migration_needed",
            new_callable=mocker.PropertyMock,
            return_value=False,
        )
        mocked_plan = mocker.patch("charm.PebbleService.plan")

        context.run(context.on.relation_changed(peer_rel, remote_unit=1), state)

        mocked_plan.assert_called_once()

    def test_fails_when_pebble_plan_errors(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        db_relation_ready: Relation,
        public_route_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        hydra_secrets: list,
        mocker: MockerFixture,
    ) -> None:
        state = create_state(
            leader=True,
            secrets=hydra_secrets,
            relations=[
                peer_relation_ready,
                db_relation_ready,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )
        mocker.patch(
            "charm.HydraCharm.migration_needed",
            new_callable=mocker.PropertyMock,
            return_value=False,
        )
        mocker.patch("charm.PebbleService.plan", side_effect=PebbleServiceError("boom"))

        with pytest.raises(
            ActionFailed, match="failed to replan the workload service"
        ) as exc_info:
            context.run(
                context.on.action(
                    "add-secret-key",
                    {"type": "system", "key": "added-secret-key-16"},
                ),
                state,
            )

        out = exc_info.value.state
        assert isinstance(out, State)
        assert out.unit_status == BlockedStatus(
            "Failed to start the service, please check the hydra container logs"
        )
        assert (
            json.loads(out.get_relation(peer_relation_ready.id).local_app_data[SECRETS_REVISION])
            == 1
        )

    def test_skips_replan_and_increments_revision_when_service_not_expected(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        hydra_secrets: list,
        mocker: MockerFixture,
    ) -> None:
        peer_rel = replace(
            peer_relation_ready,
            local_app_data={
                **peer_relation_ready.local_app_data,
                SECRETS_REVISION: json.dumps(1),
            },
        )
        state = create_state(
            leader=True,
            secrets=hydra_secrets,
            relations=[peer_rel],
        )
        mocked_plan = mocker.patch("charm.PebbleService.plan")

        out = context.run(
            context.on.action(
                "add-secret-key",
                {"type": "system", "key": "added-secret-key-16"},
            ),
            state,
        )

        mocked_plan.assert_not_called()
        assert any("not ready to replan yet" in log for log in context.action_logs)
        assert json.loads(out.get_relation(peer_rel.id).local_app_data[SECRETS_REVISION]) == 2
        secret = out.get_secret(label=SYSTEM_SECRET_LABEL)
        assert "added-secret-key-16" in secret.latest_content.values()
