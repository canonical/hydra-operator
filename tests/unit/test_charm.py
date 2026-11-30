# Copyright 2025 Canonical Ltd.
# See LICENSE file for licensing details.

import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import MagicMock, PropertyMock, call, patch

import pytest
import yaml
from charmlibs.interfaces.oauth import OAuthProvider
from charms.hydra.v0.hydra_token_hook import HydraHookRequirer
from ops import ActiveStatus, BlockedStatus, WaitingStatus
from ops.pebble import CheckLevel, CheckStatus, ServiceStatus
from ops.testing import Container, Context, Mount, PeerRelation, Relation, Secret, State
from pytest_mock import MockerFixture
from unit.conftest import create_state
from yarl import URL

from charm import HydraCharm
from cli import SchemaState
from configs import ConfigFile
from constants import (
    DATABASE_INTEGRATION_NAME,
    OAUTH_INTEGRATION_NAME,
    PEBBLE_ALIVE_CHECK_NAME,
    PEBBLE_READY_CHECK_NAME,
    PEER_INTEGRATION_NAME,
    PUBLIC_ROUTE_INTEGRATION_NAME,
    WORKLOAD_CONTAINER,
    WORKLOAD_SERVICE,
)
from exceptions import CommandExecError, MigrationError, PebbleServiceError
from integrations import InternalIngressData, PublicRouteData


class TestPebbleReadyEvent:
    """Tests for the Pebble Ready event handler."""

    def test_when_container_not_connected(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        db_relation_ready: Relation,
        public_route_relation: Relation,
        login_ui_relation_ready: Relation,
        mocked_holistic_handler: MagicMock,
    ) -> None:
        """Test that the charm waits when the workload container is not yet connected."""
        container = Container(name=WORKLOAD_CONTAINER, can_connect=False)
        relations = [
            peer_relation_ready,
            db_relation_ready,
            public_route_relation,
            login_ui_relation_ready,
        ]
        state = create_state(containers=[container], relations=relations)

        state_out = context.run(context.on.pebble_ready(container), state)

        assert isinstance(state_out.unit_status, WaitingStatus)
        assert not state_out.opened_ports
        mocked_holistic_handler.assert_not_called()

    def test_when_event_emitted(
        self,
        context: Context,
        container: Container,
        hydra_workload_version: str,
        mocked_holistic_handler: MagicMock,
    ) -> None:
        """Test the successful handling of the Pebble Ready event."""
        state = create_state(containers={container})

        state_out = context.run(context.on.pebble_ready(container), state)

        assert state_out.workload_version == hydra_workload_version
        mocked_holistic_handler.assert_called_once()


class TestLeaderElectedEvent:
    """Tests for the Leader Elected event handler."""

    def test_when_event_emitted(
        self,
        context: Context,
        mocked_holistic_handler: MagicMock,
    ) -> None:
        """Test that the leader elected event triggers the holistic handler."""
        state = create_state(
            leader=True,
        )

        context.run(context.on.leader_elected(), state)

        mocked_holistic_handler.assert_called_once()


class TestConfigChangeEvent:
    """Tests for the Config Changed event handler."""

    def test_when_event_emitted(
        self,
        context: Context,
        mocked_holistic_handler: MagicMock,
    ) -> None:
        """Test that configuration changes trigger the necessary handlers."""
        config = {"jwt_access_tokens": False}
        state = create_state(
            config=config,
        )

        context.run(context.on.config_changed(), state)

        mocked_holistic_handler.assert_called_once()

    def test_when_config_changed_updates_hydra_endpoints(
        self,
        context: Context,
        mocked_internal_ingress_data: MagicMock,
        hydra_endpoint_relation: Relation,
        mocked_holistic_handler: MagicMock,
    ) -> None:
        """Test that configuration changes trigger hydra endpoints update."""
        state = create_state(
            leader=True,
            relations=[hydra_endpoint_relation],
            config={"use_ingress_for_relations": False},
        )

        with patch("charm.HydraEndpointsProvider.send_endpoint_relation_data") as mocked_send:
            context.run(context.on.config_changed(), state)
            mocked_send.assert_called_once_with(
                str(mocked_internal_ingress_data.admin_endpoint),
                str(mocked_internal_ingress_data.public_endpoint),
            )


class TestHydraEndpointsReadyEvent:
    """Tests for the internal Hydra Endpoints Ready event."""

    def test_when_event_emitted(
        self,
        context: Context,
        mocked_internal_ingress_data: MagicMock,
        hydra_endpoint_relation: Relation,
    ) -> None:
        """Test that endpoints are sent to the relation data when ready."""
        state = create_state(leader=True, relations=[hydra_endpoint_relation])

        with patch("charm.HydraEndpointsProvider.send_endpoint_relation_data") as mocked:
            context.run(context.on.relation_created(hydra_endpoint_relation), state)
            mocked.assert_called_once_with(
                str(mocked_internal_ingress_data.admin_endpoint),
                str(mocked_internal_ingress_data.public_endpoint),
            )

    def test_when_event_emitted_and_use_ingress_for_relations_disabled(
        self,
        context: Context,
        mocker: MockerFixture,
        hydra_endpoint_relation: Relation,
    ) -> None:
        """Test that endpoints respect use_ingress_for_relations=False."""
        state = create_state(
            leader=True,
            relations=[hydra_endpoint_relation],
            config={"use_ingress_for_relations": False},
        )

        with patch("charm.InternalIngressData.load") as mocked_load:
            mocked_load.return_value = InternalIngressData(
                public_endpoint=URL("http://app.model.svc.cluster.local:4444"),
                admin_endpoint=URL("http://app.model.svc.cluster.local:4445"),
            )
            with patch("charm.HydraEndpointsProvider.send_endpoint_relation_data") as mocked_send:
                context.run(context.on.relation_created(hydra_endpoint_relation), state)
                mocked_load.assert_called_with(mocker.ANY, False)
                mocked_send.assert_called_once_with(
                    "http://app.model.svc.cluster.local:4445",
                    "http://app.model.svc.cluster.local:4444",
                )


class TestPublicRouteJoinedEvent:
    """Tests for the Public Route Joined event (via relation_changed, which triggers on.ready)."""

    def test_when_event_emitted(
        self,
        context: Context,
        public_route_relation_ready: Relation,
        mocked_holistic_handler: MagicMock,
    ) -> None:
        """Test that joining a public route integration triggers all dependent handlers."""
        state = create_state(relations=[public_route_relation_ready])

        with patch(
            "charm.HydraEndpointsProvider.send_endpoint_relation_data"
        ) as mocked_endpoints_provider:
            context.run(context.on.relation_changed(public_route_relation_ready), state)

        mocked_endpoints_provider.assert_called_once()
        mocked_holistic_handler.assert_called_once()


class TestPublicRouteChangedEvent:
    """Tests for the Public Route Changed event."""

    def test_when_event_emitted(
        self,
        context: Context,
        public_route_relation_ready: Relation,
        mocked_holistic_handler: MagicMock,
    ) -> None:
        """Test that changes in public route integration data trigger all dependent handlers."""
        state = create_state(relations=[public_route_relation_ready])

        with patch(
            "charm.HydraEndpointsProvider.send_endpoint_relation_data"
        ) as mocked_endpoints_provider:
            context.run(context.on.relation_changed(public_route_relation_ready), state)

        mocked_endpoints_provider.assert_called_once()
        mocked_holistic_handler.assert_called_once()


class TestPublicRouteBrokenEvent:
    """Tests for the Public Route Broken event."""

    def test_when_event_emitted(
        self,
        context: Context,
        public_route_relation: Relation,
        mocked_holistic_handler: MagicMock,
    ) -> None:
        """Test that breaking the public route integration triggers the holistic handler."""
        state = create_state(relations=[public_route_relation])

        context.run(context.on.relation_broken(public_route_relation), state)

        mocked_holistic_handler.assert_called_once()


class TestDatabaseCreatedEvent:
    """Tests for the Database Created event handler."""

    def test_when_container_not_connected(
        self,
        context: Context,
        db_relation_ready: Relation,
        public_route_relation: Relation,
        login_ui_relation_ready: Relation,
    ) -> None:
        """Test waiting status when container not connected."""
        container = Container(name=WORKLOAD_CONTAINER, can_connect=False)

        state = create_state(
            containers=[container],
            relations=[db_relation_ready, public_route_relation, login_ui_relation_ready],
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        assert state_out.unit_status == WaitingStatus("Container is not connected yet")
        assert not state_out.deferred

    def test_when_peer_integration_not_exists(
        self,
        context: Context,
        db_relation_ready: Relation,
        public_route_relation: Relation,
        login_ui_relation_ready: Relation,
    ) -> None:
        """Test waiting status when peer integration is missing."""
        state = create_state(
            relations=[db_relation_ready, public_route_relation, login_ui_relation_ready],
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        assert state_out.unit_status == WaitingStatus(
            f"Missing integration {PEER_INTEGRATION_NAME}"
        )

    @patch("charm.CommandLine.migrate")
    def test_when_migration_not_needed(
        self,
        mocked_cli_migrate: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
        login_ui_relation_ready: Relation,
    ) -> None:
        """Test that migration is skipped if 'migration_needed' is False."""
        public_route = Relation(
            PUBLIC_ROUTE_INTEGRATION_NAME,
            remote_app_data={"external_host": "example.com", "tls_enabled": "True"},
        )
        state = create_state(
            relations=[
                db_relation_ready,
                peer_relation_ready,
                public_route,
                login_ui_relation_ready,
            ]
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        mocked_cli_migrate.assert_not_called()
        assert isinstance(state_out.unit_status, ActiveStatus)

    @patch("charm.CommandLine.migration_status")
    @patch("charm.CommandLine.migrate")
    def test_when_not_leader_unit(
        self,
        mocked_cli_migration: MagicMock,
        mocked_migration_status: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        peer_relation: PeerRelation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
        hydra_secrets: list[Secret],
    ) -> None:
        """Test that non-leader units do not perform migration."""
        state = create_state(
            leader=False,
            secrets=hydra_secrets,
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        mocked_migration_status.assert_not_called()
        mocked_cli_migration.assert_not_called()
        assert state_out.unit_status == WaitingStatus(
            "Waiting for leader unit to run the migration"
        )

    @patch("charm.CommandLine.migrate")
    def test_when_leader_unit(
        self,
        mocked_cli_migration: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        peer_relation: PeerRelation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
        hydra_workload_version: str,
    ) -> None:
        """Test that the leader unit runs the migration."""
        state = create_state(
            leader=True,
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        mocked_cli_migration.assert_called_once()
        peer_out = state_out.get_relation(peer_relation.id)
        assert (
            peer_out.local_app_data.get(f"migration_version_{db_relation_ready.id}")
            == f'"{hydra_workload_version}"'
        )
        assert isinstance(state_out.unit_status, ActiveStatus)

    @patch("charm.CommandLine.migrate", side_effect=MigrationError)
    def test_when_migration_failed(
        self,
        mocked_cli_migration: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        peer_relation: PeerRelation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
    ) -> None:
        """Test that a failed auto-migration records no version and leaves the unit waiting."""
        state = create_state(
            leader=True,
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        mocked_cli_migration.assert_called_once()
        peer_out = state_out.get_relation(peer_relation.id)
        assert f"migration_version_{db_relation_ready.id}" not in peer_out.local_app_data
        assert state_out.unit_status == WaitingStatus("Waiting for database migration")

    @patch(
        "charm.CommandLine.migration_status",
        side_effect=[SchemaState.FRESH, SchemaState.UPGRADE_PENDING],
    )
    @patch("charm.CommandLine.migrate", side_effect=MigrationError)
    def test_when_migration_failed_part_way(
        self,
        mocked_cli_migration: MagicMock,
        mocked_migration_status: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        peer_relation: PeerRelation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
    ) -> None:
        """Test that a failed auto-migration that applied something asks for the action."""
        state = create_state(
            leader=True,
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        mocked_cli_migration.assert_called_once()
        peer_out = state_out.get_relation(peer_relation.id)
        assert f"migration_version_{db_relation_ready.id}" not in peer_out.local_app_data
        assert state_out.unit_status == BlockedStatus(
            "Database schema upgrade is pending, run the `run-migration` action"
        )

    @pytest.mark.parametrize(
        "recorded_version",
        [None, "v0.9.0"],
        ids=["new-integration-on-existing-database", "workload-upgraded"],
    )
    @patch("charm.CommandLine.migration_status", return_value=SchemaState.UPGRADE_PENDING)
    @patch("charm.CommandLine.migrate")
    def test_when_schema_upgrade_pending(
        self,
        mocked_cli_migration: MagicMock,
        mocked_migration_status: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
        recorded_version: str | None,
    ) -> None:
        """Test that a schema needing an upgrade is left for the run-migration action."""
        local_app_data = (
            {f"migration_version_{db_relation_ready.id}": json.dumps(recorded_version)}
            if recorded_version
            else {}
        )
        peer_relation = PeerRelation(PEER_INTEGRATION_NAME, local_app_data=local_app_data)
        state = create_state(
            leader=True,
            hydra_is_running=False,
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        mocked_migration_status.assert_called_once()
        mocked_cli_migration.assert_not_called()
        peer_out = state_out.get_relation(peer_relation.id)
        assert peer_out.local_app_data == local_app_data
        assert not state_out.get_container(WORKLOAD_CONTAINER).layers
        assert state_out.unit_status == BlockedStatus(
            "Database schema upgrade is pending, run the `run-migration` action"
        )

    @pytest.mark.parametrize(
        "recorded_version",
        [None, "v0.9.0"],
        ids=["new-integration-on-existing-database", "workload-upgraded"],
    )
    @patch("charm.CommandLine.migration_status", return_value=SchemaState.UP_TO_DATE)
    @patch("charm.CommandLine.migrate")
    def test_when_schema_up_to_date(
        self,
        mocked_cli_migration: MagicMock,
        mocked_migration_status: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
        hydra_workload_version: str,
        recorded_version: str | None,
    ) -> None:
        """Test that an already migrated database is recorded without migrating."""
        local_app_data = (
            {f"migration_version_{db_relation_ready.id}": json.dumps(recorded_version)}
            if recorded_version
            else {}
        )
        peer_relation = PeerRelation(PEER_INTEGRATION_NAME, local_app_data=local_app_data)
        state = create_state(
            leader=True,
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        mocked_cli_migration.assert_not_called()
        peer_out = state_out.get_relation(peer_relation.id)
        assert peer_out.local_app_data.get(
            f"migration_version_{db_relation_ready.id}"
        ) == json.dumps(hydra_workload_version)
        assert isinstance(state_out.unit_status, ActiveStatus)

    @patch("charm.CommandLine.migration_status", side_effect=MigrationError)
    @patch("charm.CommandLine.migrate")
    def test_when_migration_status_failed(
        self,
        mocked_cli_migration: MagicMock,
        mocked_migration_status: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        peer_relation: PeerRelation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
    ) -> None:
        """Test that an unknown schema state neither migrates nor records a version."""
        state = create_state(
            leader=True,
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        mocked_migration_status.assert_called_once()
        mocked_cli_migration.assert_not_called()
        peer_out = state_out.get_relation(peer_relation.id)
        assert f"migration_version_{db_relation_ready.id}" not in peer_out.local_app_data
        assert state_out.unit_status == WaitingStatus("Waiting for database migration")

    @patch("charm.CommandLine.migration_status", return_value=SchemaState.UP_TO_DATE)
    @patch("charm.CommandLine.migrate")
    def test_when_recorded_version_is_newer(
        self,
        mocked_cli_migration: MagicMock,
        mocked_migration_status: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
    ) -> None:
        """Test that a workload older than the schema is left for the run-migration action."""
        local_app_data = {f"migration_version_{db_relation_ready.id}": json.dumps("v2.0.0")}
        peer_relation = PeerRelation(PEER_INTEGRATION_NAME, local_app_data=local_app_data)
        state = create_state(
            leader=True,
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        mocked_migration_status.assert_not_called()
        mocked_cli_migration.assert_not_called()
        peer_out = state_out.get_relation(peer_relation.id)
        assert peer_out.local_app_data == local_app_data
        assert state_out.unit_status == WaitingStatus(
            "Database schema is newer than the workload, "
            "run the `run-migration` action if this is a rollback"
        )

    @pytest.mark.parametrize(
        "schema_state, earlier_records, recorded, status",
        [
            (
                SchemaState.UP_TO_DATE,
                {901: "v2.0.0"},
                False,
                WaitingStatus(
                    "Database schema is newer than the workload, "
                    "run the `run-migration` action if this is a rollback"
                ),
            ),
            (SchemaState.FRESH, {901: "v2.0.0"}, True, ActiveStatus()),
            (
                SchemaState.UPGRADE_PENDING,
                {901: "v2.0.0"},
                False,
                BlockedStatus(
                    "Database schema upgrade is pending, run the `run-migration` action"
                ),
            ),
            (None, {901: "v2.0.0"}, False, WaitingStatus("Waiting for database migration")),
            # A rollback that was resolved on a later integration no longer counts
            (SchemaState.UP_TO_DATE, {901: "v2.0.0", 902: "v1.0.0"}, True, ActiveStatus()),
            (
                SchemaState.UP_TO_DATE,
                {901: "v1.0.0", 902: "v2.0.0"},
                False,
                WaitingStatus(
                    "Database schema is newer than the workload, "
                    "run the `run-migration` action if this is a rollback"
                ),
            ),
        ],
        ids=[
            "same-schema",
            "fresh-database",
            "upgrade-pending",
            "unknown-schema",
            "rollback-resolved-since",
            "most-recent-is-newer",
        ],
    )
    @patch("charm.CommandLine.migration_status")
    @patch("charm.CommandLine.migrate")
    def test_when_an_earlier_integration_recorded_a_newer_version(
        self,
        mocked_cli_migration: MagicMock,
        mocked_migration_status: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
        schema_state: SchemaState | None,
        earlier_records: dict[int, str],
        recorded: bool,
        status: ActiveStatus | BlockedStatus | WaitingStatus,
    ) -> None:
        """Test that the most recent earlier record speaks for a schema that is kept."""
        mocked_migration_status.return_value = schema_state
        mocked_migration_status.side_effect = None if schema_state else MigrationError
        peer_relation = PeerRelation(
            PEER_INTEGRATION_NAME,
            local_app_data={
                f"migration_version_{relation_id}": json.dumps(version)
                for relation_id, version in earlier_records.items()
            },
        )
        state = create_state(
            leader=True,
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        mocked_migration_status.assert_called_once()
        peer_out = state_out.get_relation(peer_relation.id)
        key = f"migration_version_{db_relation_ready.id}"
        assert (key in peer_out.local_app_data) is recorded
        assert mocked_cli_migration.called is (schema_state is SchemaState.FRESH)
        assert state_out.unit_status == status

    @patch("charm.CommandLine.migration_status", return_value=SchemaState.UP_TO_DATE)
    def test_upgrade_below_a_version_recorded_by_an_earlier_integration(
        self,
        mocked_migration_status: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
    ) -> None:
        """Test that the record of this integration alone decides once it exists."""
        peer_relation = PeerRelation(
            PEER_INTEGRATION_NAME,
            local_app_data={
                "migration_version_901": json.dumps("v2.0.0"),
                f"migration_version_{db_relation_ready.id}": json.dumps("v1.0.0"),
            },
        )
        state = create_state(
            leader=True,
            workload_version="v1.5.0",
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        peer_out = state_out.get_relation(peer_relation.id)
        assert peer_out.local_app_data[f"migration_version_{db_relation_ready.id}"] == json.dumps(
            "v1.5.0"
        )
        assert isinstance(state_out.unit_status, ActiveStatus)

    @patch("charm.CommandLine.migrate", side_effect=MigrationError)
    def test_automatic_migration_is_attempted_once_per_hook(
        self,
        mocked_cli_migration: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        peer_relation: PeerRelation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
        hydra_secrets: list[Secret],
    ) -> None:
        """Test that a deferred event replayed in the same hook does not migrate again."""
        state = create_state(
            leader=True,
            secrets=hydra_secrets,
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )
        deferred = context.on.update_status().deferred(handler=HydraCharm._on_holistic_handler)

        context.run(context.on.update_status(), replace(state, deferred=[deferred]))

        mocked_cli_migration.assert_called_once()

    @patch("charm.CommandLine.get_hydra_service_version", return_value=None)
    def test_when_workload_version_unknown_on_a_non_leader(
        self,
        mocked_version: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        peer_relation: PeerRelation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
        hydra_secrets: list[Secret],
    ) -> None:
        """Test that an unknown version is reported as such, not as a wait for the leader."""
        state = create_state(
            leader=False,
            secrets=hydra_secrets,
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        assert state_out.unit_status == WaitingStatus("Waiting for the workload version")

    @patch("charm.CommandLine.migration_status", return_value=SchemaState.UPGRADE_PENDING)
    def test_schema_is_not_checked_while_something_else_is_missing(
        self,
        mocked_migration_status: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        peer_relation: PeerRelation,
        public_route_relation_ready: Relation,
    ) -> None:
        """Test that the database is only asked when the migration is what holds the unit back."""
        state = create_state(
            leader=True,
            relations=[db_relation_ready, peer_relation, public_route_relation_ready],
        )

        context.run(context.on.relation_changed(db_relation_ready), state)

        mocked_migration_status.assert_not_called()

    @patch("charm.CommandLine.migration_status", return_value=SchemaState.UPGRADE_PENDING)
    def test_status_outside_the_holistic_handler(
        self,
        mocked_migration_status: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        peer_relation: PeerRelation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
        hydra_secrets: list[Secret],
    ) -> None:
        """Test that the leader reports the schema state after an event that reconciles nothing."""
        state = create_state(
            leader=True,
            secrets=hydra_secrets,
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )
        container = state.get_container(WORKLOAD_CONTAINER)
        check_info = next(iter(container.check_infos))

        state_out = context.run(context.on.pebble_check_failed(container, check_info), state)

        mocked_migration_status.assert_called_once()
        assert state_out.unit_status == BlockedStatus(
            "Database schema upgrade is pending, run the `run-migration` action"
        )

    @patch("charm.CommandLine.get_hydra_service_version", return_value=None)
    @patch("charm.CommandLine.migration_status")
    def test_when_workload_version_unknown(
        self,
        mocked_migration_status: MagicMock,
        mocked_version: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        peer_relation: PeerRelation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
    ) -> None:
        """Test that nothing is checked or recorded while the workload version is unknown."""
        state = create_state(
            leader=True,
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )

        state_out = context.run(context.on.relation_changed(db_relation_ready), state)

        mocked_migration_status.assert_not_called()
        mocked_version.assert_called_once()
        peer_out = state_out.get_relation(peer_relation.id)
        assert f"migration_version_{db_relation_ready.id}" not in peer_out.local_app_data
        assert state_out.unit_status == WaitingStatus("Waiting for the workload version")


class TestDatabaseBrokenEvent:
    """Tests for the Database Broken event."""

    def test_when_event_emitted(
        self,
        context: Context,
        db_relation_ready: Relation,
        mocked_holistic_handler: MagicMock,
    ) -> None:
        """Test that breaking the database integration triggers the holistic handler."""
        state = create_state(
            relations=[db_relation_ready],
        )

        context.run(context.on.relation_broken(db_relation_ready), state)

        mocked_holistic_handler.assert_called_once()

    def test_keeps_the_migration_record(
        self,
        context: Context,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
    ) -> None:
        """Test that the record survives the event, which also fires on a unit being removed."""
        state = create_state(
            leader=True,
            relations=[db_relation_ready, peer_relation_ready],
        )

        state_out = context.run(context.on.relation_broken(db_relation_ready), state)

        peer_out = state_out.get_relation(peer_relation_ready.id)
        assert peer_out.local_app_data == peer_relation_ready.local_app_data

    def test_stopped_service_does_not_fail_the_liveness_probe(
        self,
        context: Context,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
        hydra_secrets: list[Secret],
    ) -> None:
        """Test that the alive check has no level while the service is stopped."""
        state = create_state(
            secrets=hydra_secrets,
            relations=[
                db_relation_ready,
                peer_relation_ready,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )

        state_out = context.run(context.on.relation_broken(db_relation_ready), state)

        container_out = state_out.get_container(WORKLOAD_CONTAINER)
        assert container_out.service_statuses[WORKLOAD_SERVICE] == ServiceStatus.INACTIVE
        assert container_out.plan.checks[PEBBLE_ALIVE_CHECK_NAME].level == CheckLevel.UNSET
        assert container_out.plan.checks[PEBBLE_READY_CHECK_NAME].level == CheckLevel.READY

        state_out = context.run(context.on.relation_changed(db_relation_ready), state_out)

        container_out = state_out.get_container(WORKLOAD_CONTAINER)
        assert container_out.service_statuses[WORKLOAD_SERVICE] == ServiceStatus.ACTIVE
        assert container_out.plan.checks[PEBBLE_ALIVE_CHECK_NAME].level == CheckLevel.ALIVE


class TestPebbleCheckRecoveredEvent:
    """Tests for the Pebble Check Recovered event."""

    @patch("charm.CommandLine.migrate")
    def test_retries_failed_auto_migration(
        self,
        mocked_cli_migration: MagicMock,
        context: Context,
        db_relation_ready: Relation,
        peer_relation: PeerRelation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
        hydra_workload_version: str,
    ) -> None:
        """Test that a migration that failed on database creation is retried on recovery."""
        state = create_state(
            leader=True,
            relations=[
                db_relation_ready,
                peer_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )
        mocked_cli_migration.side_effect = MigrationError
        state = context.run(context.on.relation_changed(db_relation_ready), state)
        assert isinstance(state.unit_status, WaitingStatus)

        mocked_cli_migration.side_effect = None
        container = state.get_container(WORKLOAD_CONTAINER)
        check_info = list(container.check_infos)[0]
        state_out = context.run(context.on.pebble_check_recovered(container, check_info), state)

        assert mocked_cli_migration.call_count == 2
        peer_out = state_out.get_relation(peer_relation.id)
        assert peer_out.local_app_data.get(
            f"migration_version_{db_relation_ready.id}"
        ) == json.dumps(hydra_workload_version)
        assert isinstance(state_out.unit_status, ActiveStatus)


class TestTokenHookReadyEvent:
    """Tests for the Token Hook Ready event."""

    def test_when_event_emitted(
        self,
        context: Context,
        token_hook_relation: Relation,
        mocked_holistic_handler: MagicMock,
    ) -> None:
        """Test that token hook readiness triggers the holistic handler."""
        state = create_state(relations=[token_hook_relation])

        context.run(context.on.custom(HydraHookRequirer.on.ready, token_hook_relation), state)

        mocked_holistic_handler.assert_called_once()


class TestTokenHookUnavailableEvent:
    """Tests for the Token Hook Unavailable event."""

    def test_when_event_emitted(
        self,
        context: Context,
        token_hook_relation: Relation,
        mocked_holistic_handler: MagicMock,
    ) -> None:
        """Test that token hook unavailability triggers the holistic handler."""
        state = create_state(relations=[token_hook_relation])

        context.run(
            context.on.custom(HydraHookRequirer.on.unavailable, token_hook_relation), state
        )

        mocked_holistic_handler.assert_called_once()


class TestOAuthIntegrationCreatedEvent:
    """Tests for the OAuth Integration Created event."""

    def test_when_event_emitted(
        self,
        context: Context,
        mocked_public_route_data: PublicRouteData,
        mocked_internal_ingress_data: InternalIngressData,
        oauth_relation: Relation,
    ) -> None:
        """Test that creating an OAuth integration correctly sets provider info in relation data."""
        state = create_state(leader=True, relations=[oauth_relation])

        expected_public_url = str(mocked_public_route_data.url)
        expected_admin_url = str(mocked_internal_ingress_data.admin_endpoint)

        with (
            patch("charm.ConfigFile.from_sources", return_value=ConfigFile("config")),
            patch("charm.NOOP_CONDITIONS", new=[]),
            patch("charm.OAuthProvider.set_provider_info_in_relation_data") as mocked_provider,
        ):
            context.run(context.on.relation_created(oauth_relation), state)

        mocked_provider.assert_called_once()
        assert mocked_provider.call_args == call(
            issuer_url=f"{expected_public_url}",
            authorization_endpoint=f"{expected_public_url}/oauth2/auth",
            token_endpoint=f"{expected_public_url}/oauth2/token",
            introspection_endpoint=f"{expected_admin_url}/admin/oauth2/introspect",
            userinfo_endpoint=f"{expected_public_url}/userinfo",
            jwks_endpoint=f"{expected_public_url}/.well-known/jwks.json",
            scope="openid profile email phone",
            groups=None,
            jwt_access_token=True,
        )


@pytest.mark.xfail(
    reason="We no longer remove clients on relation removal, see https://github.com/canonical/hydra-operator/issues/268"
)
class TestOAuthClientDeletedEvent:
    """Tests for the OAuth Client Deleted event."""

    @pytest.fixture(autouse=True)
    def mocked_database_integration(self, mocker: MockerFixture) -> MagicMock:
        return mocker.patch("charm.database_integration_exists", return_value=True)

    @pytest.fixture(autouse=True)
    def mocked_database_integration_data(self, mocker: MockerFixture) -> MagicMock:
        return mocker.patch("charm.DatabaseRequires.is_resource_created", return_value=True)

    @pytest.fixture(autouse=True)
    def mocked_public_route_ready(self, mocker: MockerFixture) -> MagicMock:
        return mocker.patch("charm.IstioIngressRouteRequirer.is_ready", return_value=True)

    @pytest.fixture(autouse=True)
    def migration_needed(self, mocker: MockerFixture) -> None:
        mocker.patch(
            "charm.HydraCharm.migration_needed", new_callable=PropertyMock, return_value=False
        )

    def test_when_peer_integration_not_exists(
        self,
        context: Context,
        public_route_integration_data: PublicRouteData,
    ) -> None:
        """Test waiting status when peer integration is missing during client deletion."""
        relation = Relation(OAUTH_INTEGRATION_NAME)
        state = create_state(leader=True, relations=[relation], hydra_is_running=True)

        with patch(
            "charm.CommandLine.delete_oauth_client", return_value="client_id"
        ) as mocked_cli:
            state_out = context.run(
                context.on.custom(
                    OAuthProvider.on.client_deleted,
                    relation_id=relation.id,
                ),
                state,
            )

        mocked_cli.assert_not_called()
        assert state_out.unit_status == WaitingStatus(
            f"Missing integration {PEER_INTEGRATION_NAME}"
        )

    def test_when_oauth_client_deletion_failed(
        self,
        context: Context,
        public_route_integration_data: PublicRouteData,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Test handling of client deletion failure."""
        relation = Relation(OAUTH_INTEGRATION_NAME)
        app_data = {f"oauth_{relation.id}": json.dumps({"client_id": "client_id"})}
        peer = PeerRelation(PEER_INTEGRATION_NAME, local_app_data=app_data)
        state = create_state(leader=True, relations=[relation, peer], hydra_is_running=True)

        with (
            caplog.at_level("ERROR"),
            patch(
                "charm.CommandLine.delete_oauth_client", side_effect=CommandExecError
            ) as mocked_cli,
        ):
            state_out = context.run(
                context.on.custom(
                    OAuthProvider.on.client_deleted,
                    relation_id=relation.id,
                ),
                state,
            )

        mocked_cli.assert_called_once_with("client_id")
        assert (
            f"Failed to delete the OAuth client bound with the oauth integration: {relation.id}"
            in caplog.text
        )
        peer_out = state_out.get_relation(peer.id)
        key = f"oauth_{relation.id}"
        assert key in peer_out.local_app_data

    def test_when_event_emitted(
        self,
        context: Context,
        public_route_integration_data: PublicRouteData,
    ) -> None:
        """Test successful deletion of OAuth client."""
        relation = Relation(OAUTH_INTEGRATION_NAME)
        app_data = {f"oauth_{relation.id}": json.dumps({"client_id": "client_id"})}
        peer = PeerRelation(PEER_INTEGRATION_NAME, local_app_data=app_data)
        state = create_state(leader=True, relations=[relation, peer], hydra_is_running=True)

        def trigger(charm: HydraCharm):
            charm.oauth_provider.on.client_deleted.emit(
                relation_id=relation.id,
            )

        with patch(
            "charm.CommandLine.delete_oauth_client", return_value="client_id"
        ) as mocked_cli:
            state_out = context.run(trigger, state)

        mocked_cli.assert_called_once_with("client_id")

        peer_out = state_out.get_relation(peer.id)
        key = f"oauth_{relation.id}"
        assert key not in peer_out.local_app_data


class TestServiceLifecycle:
    """Tests for the workload service across events, on the real Pebble service layer."""

    @pytest.fixture
    def state(
        self,
        tmp_path: Path,
        container: Container,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
        hydra_secrets: list[Secret],
    ) -> State:
        # Keep the pushed config file across events, as the workload container does
        container = replace(
            container, mounts={"config": Mount(location="/etc/config", source=tmp_path)}
        )
        return create_state(
            secrets=hydra_secrets,
            containers=[container],
            relations=[
                db_relation_ready,
                peer_relation_ready,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
        )

    def test_stopped_service_is_started_again(self, context: Context, state: State) -> None:
        """Test that a stopped service is started even when its config did not change."""
        state = context.run(context.on.update_status(), state)
        container = state.get_container(WORKLOAD_CONTAINER)
        assert container.service_statuses[WORKLOAD_SERVICE] == ServiceStatus.ACTIVE

        stopped = replace(container, service_statuses={WORKLOAD_SERVICE: ServiceStatus.INACTIVE})
        state_out = context.run(context.on.update_status(), replace(state, containers=[stopped]))

        container_out = state_out.get_container(WORKLOAD_CONTAINER)
        assert container_out.service_statuses[WORKLOAD_SERVICE] == ServiceStatus.ACTIVE

    def test_invalid_public_path_prefix_changes_nothing(
        self, context: Context, state: State, tmp_path: Path
    ) -> None:
        """Test that the route and the config keep the last prefix while it is invalid."""

        def published(state: State) -> tuple[str, str]:
            route = next(r for r in state.relations if r.endpoint == PUBLIC_ROUTE_INTEGRATION_NAME)
            return route.local_app_data["config"], (tmp_path / "hydra.yaml").read_text()

        state = context.run(
            context.on.config_changed(), replace(state, config={"public_path_prefix": "/sso"})
        )

        before = published(state)
        assert '"/sso/oauth2"' in before[0]
        config = yaml.safe_load(before[1])
        assert config["urls"]["self"]["issuer"] == "https://example.com/sso"
        assert config["serve"]["cookies"]["paths"]["session"] == "/sso"

        state = context.run(
            context.on.config_changed(), replace(state, config={"public_path_prefix": "s s"})
        )

        assert state.unit_status == BlockedStatus("Invalid configuration: public_path_prefix")
        assert published(state) == before

    @staticmethod
    def stopped_with_a_failing_check(state: State) -> State:
        container = state.get_container(WORKLOAD_CONTAINER)
        failing_check = replace(
            next(iter(container.check_infos)), status=CheckStatus.DOWN, failures=5
        )
        stopped = replace(
            container,
            service_statuses={WORKLOAD_SERVICE: ServiceStatus.INACTIVE},
            check_infos=[failing_check],
        )
        return replace(state, containers=[stopped])

    def test_service_stopped_by_the_charm_is_not_reported_as_failing(
        self, context: Context, state: State, db_relation: Relation
    ) -> None:
        """Test that the status names the real blocker while the service is stopped."""
        # The database integration is back, but its credentials are not there yet
        relations = [r for r in state.relations if r.endpoint != DATABASE_INTEGRATION_NAME]
        state = replace(
            self.stopped_with_a_failing_check(state), relations=[*relations, db_relation]
        )

        state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == WaitingStatus("Waiting for database creation")

    def test_service_kept_stopped_for_a_migration_is_not_reported_as_failing(
        self, context: Context, state: State, peer_relation: PeerRelation
    ) -> None:
        """Test that a pending migration is the status, not the stopped service."""
        # A non-leader with no migration record yet: everything else is in place
        relations = [r for r in state.relations if r.endpoint != PEER_INTEGRATION_NAME]
        state = replace(
            self.stopped_with_a_failing_check(state),
            leader=False,
            relations=[*relations, peer_relation],
        )

        state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == WaitingStatus(
            "Waiting for leader unit to run the migration"
        )

    def test_service_that_should_run_but_does_not_is_reported_as_failing(
        self, context: Context, state: State
    ) -> None:
        """Test the status of a service that exited right after its start.

        Older Pebble reports such a service as inactive, like one stopped on purpose.
        """
        state = self.stopped_with_a_failing_check(state)
        container = state.get_container(WORKLOAD_CONTAINER)
        check_info = next(iter(container.check_infos))

        state_out = context.run(context.on.pebble_check_failed(container, check_info), state)

        assert state_out.unit_status == BlockedStatus(
            f"Failed to start the service, please check the {WORKLOAD_CONTAINER} container logs"
        )


class TestHolisticHandler:
    """Tests for the Holistic Handler (update_status/reconciliation)."""

    def test_when_container_not_connected(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        db_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        public_route_relation_ready: Relation,
    ) -> None:
        """Test waiting status when container not connected."""
        state = create_state(
            containers=[Container(name=WORKLOAD_CONTAINER, can_connect=False)],
            relations=[
                peer_relation_ready,
                db_relation_ready,
                login_ui_relation_ready,
                public_route_relation_ready,
            ],
        )

        state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == WaitingStatus("Container is not connected yet")

    def test_when_database_integration_missing(
        self,
        context: Context,
    ) -> None:
        """Test blocked status when database integration is missing."""
        with patch("charm.database_integration_exists", return_value=False):
            state = create_state()
            state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == BlockedStatus(
            f"Missing integration {DATABASE_INTEGRATION_NAME}"
        )

    def test_when_no_public_route_integration(
        self,
        context: Context,
        peer_relation_ready: PeerRelation,
        db_relation_ready: Relation,
        login_ui_relation_ready: Relation,
    ) -> None:
        """Test blocked status when public route integration is missing."""
        state = create_state(
            relations=[peer_relation_ready, db_relation_ready, login_ui_relation_ready]
        )

        with patch("charm.public_route_integration_exists", return_value=False):
            state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == BlockedStatus(
            f"Missing required relation with {PUBLIC_ROUTE_INTEGRATION_NAME}"
        )

    def test_when_public_route_not_ready(
        self,
        context: Context,
        public_route_relation: Relation,
        login_ui_relation_ready: Relation,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
    ) -> None:
        """Test waiting status when public route is not ready."""
        state = create_state(
            relations=[
                peer_relation_ready,
                db_relation_ready,
                public_route_relation,
                login_ui_relation_ready,
            ]
        )

        state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == WaitingStatus("Waiting for ingress to be ready")

    def test_when_public_route_not_secured(
        self,
        context: Context,
        login_ui_relation_ready: Relation,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
    ) -> None:
        """Test blocked status when public route is not secured/HTTPS in production mode."""
        relation = Relation(
            PUBLIC_ROUTE_INTEGRATION_NAME,
            remote_app_data={"external_host": "example.com", "scheme": "http"},
        )
        state = create_state(
            relations=[peer_relation_ready, db_relation_ready, relation, login_ui_relation_ready]
        )

        state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == BlockedStatus(
            "Requires a secure (HTTPS) public ingress. "
            "Either enable HTTPS on public ingress or set 'dev' config to true for local development."
        )

    def test_when_public_path_prefix_invalid(
        self,
        context: Context,
        public_route_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
    ) -> None:
        """Test blocked status when the public path prefix is not a path."""
        state = create_state(
            relations=[
                peer_relation_ready,
                db_relation_ready,
                public_route_relation_ready,
                login_ui_relation_ready,
            ],
            config={"public_path_prefix": "s s"},
        )

        state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == BlockedStatus("Invalid configuration: public_path_prefix")

    def test_when_database_not_ready(
        self,
        context: Context,
        public_route_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        db_relation: Relation,
        peer_relation_ready: PeerRelation,
    ) -> None:
        """Test waiting status when database is not ready."""
        state = create_state(
            relations=[
                peer_relation_ready,
                db_relation,
                public_route_relation_ready,
                login_ui_relation_ready,
            ]
        )

        with (
            patch("charm.DatabaseRequires.is_resource_created", return_value=False),
        ):
            state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == WaitingStatus("Waiting for database creation")

    def test_when_migration_is_needed(
        self,
        context: Context,
        public_route_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
    ) -> None:
        """Test waiting status when migration is needed."""
        state = create_state(
            relations=[
                peer_relation_ready,
                db_relation_ready,
                public_route_relation_ready,
                login_ui_relation_ready,
            ]
        )

        with (
            patch("charm.migration_is_ready", return_value=False),
        ):
            state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == WaitingStatus("Waiting for database migration")

    def test_when_secrets_not_ready(
        self,
        context: Context,
        public_route_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
    ) -> None:
        """Test waiting status when secrets are not ready."""
        state = create_state(
            relations=[
                peer_relation_ready,
                db_relation_ready,
                public_route_relation_ready,
                login_ui_relation_ready,
            ]
        )

        with (
            patch("charm.secrets_is_ready", return_value=False),
        ):
            state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == WaitingStatus("Waiting for secrets creation")

    def test_when_login_ui_not_ready(
        self,
        context: Context,
        public_route_relation_ready: Relation,
        login_ui_relation: Relation,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
    ) -> None:
        """Test waiting status when login UI is not ready."""
        state = create_state(
            relations=[
                peer_relation_ready,
                db_relation_ready,
                public_route_relation_ready,
                login_ui_relation,
            ]
        )

        state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == WaitingStatus("Waiting for login UI to be ready")

    def test_when_login_ui_has_no_device_urls(
        self,
        context: Context,
        public_route_relation_ready: Relation,
        login_ui_relation: Relation,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
    ) -> None:
        """Test that a login UI without the device flow is enough to configure Hydra."""
        login_ui_relation = replace(
            login_ui_relation,
            remote_app_data={
                "consent_url": "https://login-ui.example.com/consent",
                "error_url": "https://login-ui.example.com/error",
                "login_url": "https://login-ui.example.com/login",
                "oidc_error_url": "https://login-ui.example.com/oidc_error",
            },
        )
        state = create_state(
            relations=[
                peer_relation_ready,
                db_relation_ready,
                public_route_relation_ready,
                login_ui_relation,
            ]
        )

        with patch("charm.PebbleService.plan") as mocked_plan:
            state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == ActiveStatus()
        hydra_urls = yaml.safe_load(str(mocked_plan.call_args.args[1]))["urls"]
        assert "device" not in hydra_urls
        assert hydra_urls["login"] == "https://login-ui.example.com/login"

    def test_when_login_ui_has_device_urls(
        self,
        context: Context,
        public_route_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
    ) -> None:
        """Test that Hydra is given the device flow URLs the login UI publishes."""
        state = create_state(
            relations=[
                peer_relation_ready,
                db_relation_ready,
                public_route_relation_ready,
                login_ui_relation_ready,
            ]
        )

        with patch("charm.PebbleService.plan") as mocked_plan:
            state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == ActiveStatus()
        hydra_urls = yaml.safe_load(str(mocked_plan.call_args.args[1]))["urls"]
        assert hydra_urls["device"] == {
            "verification": "https://login-ui.example.com/device_verification",
            "success": "https://login-ui.example.com/post_device_done",
        }

    def test_when_pebble_plan_failed(
        self,
        context: Context,
        public_route_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
    ) -> None:
        """Test blocked status when Pebble plan fails."""
        state = create_state(
            relations=[
                peer_relation_ready,
                db_relation_ready,
                public_route_relation_ready,
                login_ui_relation_ready,
            ]
        )

        with (
            patch("charm.ConfigFile.from_sources", return_value=ConfigFile("config")),
            patch("charm.NOOP_CONDITIONS", new=[]),
            patch("charm.PebbleService.plan", side_effect=PebbleServiceError),
            # The ready check has not failed yet in the hook where the start fails
            patch("charm.WorkloadService.is_failing", return_value=False),
            # Patch all checks to True
            patch("charm.login_ui_is_ready", return_value=True),
            patch("charm.database_resource_is_created", return_value=True),
            patch("charm.secrets_is_ready", return_value=True),
        ):
            state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == BlockedStatus(
            f"Failed to start the service, please check the {WORKLOAD_CONTAINER} container logs"
        )

    def test_when_succeeds(
        self,
        context: Context,
        public_route_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
    ) -> None:
        """Test active status when all conditions are met."""
        state = create_state(
            relations=[
                peer_relation_ready,
                db_relation_ready,
                public_route_relation_ready,
                login_ui_relation_ready,
            ]
        )

        with (
            patch("charm.ConfigFile.from_sources", return_value=ConfigFile("config")),
            patch("charm.NOOP_CONDITIONS", new=[]),
            patch("charm.WorkloadService.is_running", return_value=True),
            patch("charm.login_ui_is_ready", return_value=True),
            patch("charm.database_resource_is_created", return_value=True),
            patch("charm.secrets_is_ready", return_value=True),
        ):
            state_out = context.run(context.on.update_status(), state)

        assert state_out.unit_status == ActiveStatus()

    def test_does_not_publish_oauth_provider_info_when_not_ready(
        self,
        context: Context,
        public_route_relation_ready: Relation,
        oauth_relation: Relation,
    ) -> None:
        """Test that a blocked charm does not advertise endpoints it cannot serve."""
        state = create_state(relations=[public_route_relation_ready, oauth_relation])

        with patch("charm.OAuthProvider.set_provider_info_in_relation_data") as mocked_provider:
            state_out = context.run(context.on.update_status(), state)

        assert isinstance(state_out.unit_status, BlockedStatus)
        mocked_provider.assert_not_called()

    def test_publishes_oauth_provider_info_when_ready(
        self,
        context: Context,
        public_route_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
        oauth_relation: Relation,
    ) -> None:
        """Test that provider info is published once every readiness condition is met."""
        state = create_state(
            relations=[
                peer_relation_ready,
                db_relation_ready,
                public_route_relation_ready,
                login_ui_relation_ready,
                oauth_relation,
            ]
        )

        with (
            patch("charm.ConfigFile.from_sources", return_value=ConfigFile("config")),
            patch("charm.NOOP_CONDITIONS", new=[]),
            patch("charm.WorkloadService.is_running", return_value=True),
            patch("charm.OAuthProvider.set_provider_info_in_relation_data") as mocked_provider,
        ):
            context.run(context.on.update_status(), state)

        mocked_provider.assert_called_once()

    def test_publishes_oauth_provider_info_under_public_path_prefix(
        self,
        context: Context,
        public_route_relation_ready: Relation,
        login_ui_relation_ready: Relation,
        db_relation_ready: Relation,
        peer_relation_ready: PeerRelation,
        oauth_relation: Relation,
    ) -> None:
        """Test that the issuer and the public endpoints carry the public path prefix."""
        state = create_state(
            relations=[
                peer_relation_ready,
                db_relation_ready,
                public_route_relation_ready,
                login_ui_relation_ready,
                oauth_relation,
            ],
            config={"public_path_prefix": "/sso"},
        )

        with (
            patch("charm.ConfigFile.from_sources", return_value=ConfigFile("config")),
            patch("charm.NOOP_CONDITIONS", new=[]),
            patch("charm.WorkloadService.is_running", return_value=True),
            patch("charm.OAuthProvider.set_provider_info_in_relation_data") as mocked_provider,
        ):
            context.run(context.on.update_status(), state)

        assert mocked_provider.call_args.kwargs["issuer_url"] == "https://example.com/sso"
        assert (
            mocked_provider.call_args.kwargs["authorization_endpoint"]
            == "https://example.com/sso/oauth2/auth"
        )
