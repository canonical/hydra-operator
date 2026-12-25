#!/usr/bin/env python3
# Copyright 2023 Canonical Ltd.
# See LICENSE file for licensing details.

# Learn more at: https://juju.is/docs/sdk

"""A Juju charm for Ory Hydra."""

import json
import logging
from functools import cached_property
from secrets import token_hex
from typing import Any

from charmlibs.interfaces.oauth import OAuthProvider
from charms.data_platform_libs.v0.data_interfaces import DatabaseRequires
from charms.grafana_k8s.v0.grafana_dashboard import GrafanaDashboardProvider
from charms.hydra.v0.hydra_endpoints import HydraEndpointsProvider
from charms.hydra.v0.hydra_token_hook import HydraHookRequirer
from charms.identity_platform_login_ui_operator.v0.login_ui_endpoints import (
    LoginUIEndpointsRequirer,
)
from charms.loki_k8s.v1.loki_push_api import LogForwarder
from charms.observability_libs.v0.kubernetes_compute_resources_patch import (
    K8sResourcePatchFailedEvent,
    KubernetesComputeResourcesPatch,
    ResourceRequirements,
    adjust_resource_requirements,
)
from charms.prometheus_k8s.v0.prometheus_scrape import MetricsEndpointProvider
from charms.tempo_coordinator_k8s.v0.tracing import TracingEndpointRequirer
from charms.traefik_k8s.v0.traefik_route import TraefikRouteRequirer
from ops import EventBase, PebbleCheckFailedEvent, PebbleCheckRecoveredEvent
from ops.charm import (
    ActionEvent,
    CharmBase,
    CollectStatusEvent,
    ConfigChangedEvent,
    RelationBrokenEvent,
    RelationEvent,
    RelationJoinedEvent,
    WorkloadEvent,
)
from ops.main import main
from ops.model import (
    ActiveStatus,
    BlockedStatus,
    MaintenanceStatus,
    StatusBase,
    WaitingStatus,
)
from ops.pebble import Layer

from cli import CommandLine, OAuthClient, SchemaState
from configs import CharmConfig, ConfigFile
from constants import (
    ADMIN_PORT,
    COOKIE_SECRET,
    DATABASE_INTEGRATION_NAME,
    DEFAULT_OAUTH_SCOPES,
    GRAFANA_DASHBOARD_INTEGRATION_NAME,
    HYDRA_TOKEN_HOOK_INTEGRATION_NAME,
    INTERNAL_ROUTE_INTEGRATION_NAME,
    LOGGING_RELATION_NAME,
    LOGIN_UI_INTEGRATION_NAME,
    OAUTH_INTEGRATION_NAME,
    PEBBLE_READY_CHECK_NAME,
    PEER_INTEGRATION_NAME,
    PROMETHEUS_SCRAPE_INTEGRATION_NAME,
    PUBLIC_ROUTE_INTEGRATION_NAME,
    SECRETS_REVISION,
    SYSTEM_SECRET,
    TEMPO_TRACING_INTEGRATION_NAME,
    WORKLOAD_CONTAINER,
)
from exceptions import (
    ClientDoesNotExistError,
    MigrationError,
    OAuthClientListingError,
    PebbleServiceError,
)
from integrations import (
    DatabaseConfig,
    HydraHookData,
    InternalIngressData,
    LoginUIEndpointData,
    PeerData,
    PublicRouteData,
    TracingData,
)
from oauth import OAuthReconciler
from oauth_client_listing import OAuthClientRetriever
from secret import HydraSecrets, Secrets
from services import PebbleService, WorkloadService
from utils import (
    NOOP_CONDITIONS,
    container_connectivity,
    database_integration_exists,
    database_resource_is_created,
    is_newer_version,
    login_ui_integration_exists,
    login_ui_is_ready,
    migration_is_ready,
    peer_integration_exists,
    public_route_integration_exists,
    public_route_is_ready,
    public_route_is_secure,
    secrets_is_ready,
)

logger = logging.getLogger(__name__)


class HydraCharm(CharmBase):
    def __init__(self, *args: Any) -> None:
        super().__init__(*args)

        # What happened in this charm run; nothing here outlives the hook
        self._migration_attempted = False
        self._plan_failed = False

        self.peer_data = PeerData(self.model)
        self.secrets = Secrets(self.model)
        self.hydra_secrets = HydraSecrets(self.secrets)
        self.charm_config = CharmConfig(self.config, self.model)

        self._container = self.unit.get_container(WORKLOAD_CONTAINER)
        self._workload_service = WorkloadService(self.unit)
        self._pebble_service = PebbleService(self.unit)
        self._cli = CommandLine(self._container)

        self.token_hook = HydraHookRequirer(
            self,
            relation_name=HYDRA_TOKEN_HOOK_INTEGRATION_NAME,
        )

        self.database_requirer = DatabaseRequires(
            self,
            relation_name=DATABASE_INTEGRATION_NAME,
            database_name=f"{self.model.name}_{self.app.name}",
            extra_user_roles="SUPERUSER",
        )

        # ingress via raw traefik routing configuration
        self.internal_ingress = TraefikRouteRequirer(
            self,
            self.model.get_relation(INTERNAL_ROUTE_INTEGRATION_NAME),
            INTERNAL_ROUTE_INTEGRATION_NAME,
            raw=True,
        )

        # public route via raw traefik routing configuration
        self.public_route = TraefikRouteRequirer(
            self,
            self.model.get_relation(PUBLIC_ROUTE_INTEGRATION_NAME),
            PUBLIC_ROUTE_INTEGRATION_NAME,
            raw=True,
        )

        self.oauth_provider = OAuthProvider(self)
        self._oauth_reconciler = OAuthReconciler(
            self.model, self.peer_data, self.oauth_provider, self._cli
        )

        self.login_ui_requirer = LoginUIEndpointsRequirer(
            self, relation_name=LOGIN_UI_INTEGRATION_NAME
        )

        self.hydra_endpoints_provider = HydraEndpointsProvider(self)

        self.metrics_endpoint = MetricsEndpointProvider(
            self,
            relation_name=PROMETHEUS_SCRAPE_INTEGRATION_NAME,
            jobs=[
                {
                    "job_name": "hydra_metrics",
                    "metrics_path": "/admin/metrics/prometheus",
                    "static_configs": [
                        {
                            "targets": [f"*:{ADMIN_PORT}"],
                        }
                    ],
                }
            ],
        )

        self.resources_patch = KubernetesComputeResourcesPatch(
            self,
            WORKLOAD_CONTAINER,
            resource_reqs_func=self._resource_reqs_from_config,
        )

        # Loki logging relation
        self._log_forwarder = LogForwarder(self, relation_name=LOGGING_RELATION_NAME)

        self._grafana_dashboards = GrafanaDashboardProvider(
            self,
            relation_name=GRAFANA_DASHBOARD_INTEGRATION_NAME,
        )

        self.tracing_requirer = TracingEndpointRequirer(
            self, relation_name=TEMPO_TRACING_INTEGRATION_NAME, protocols=["otlp_http"]
        )

        self.framework.observe(self.on.hydra_pebble_ready, self._on_hydra_pebble_ready)
        self.framework.observe(self.on.hydra_pebble_check_failed, self._on_pebble_check_failed)
        self.framework.observe(
            self.on.hydra_pebble_check_recovered, self._on_pebble_check_recovered
        )
        self.framework.observe(self.on.update_status, self._on_holistic_handler)
        self.framework.observe(self.on.leader_elected, self._on_holistic_handler)
        self.framework.observe(self.on.config_changed, self._on_config_changed)
        self.framework.observe(self.on.collect_unit_status, self._on_collect_status)

        # secrets
        self.framework.observe(self.on.secret_changed, self._on_holistic_handler)

        # peers
        self.framework.observe(
            self.on[PEER_INTEGRATION_NAME].relation_created, self._on_holistic_handler
        )
        self.framework.observe(
            self.on[PEER_INTEGRATION_NAME].relation_changed, self._on_holistic_handler
        )

        # hooks
        self.framework.observe(self.token_hook.on.ready, self._on_holistic_handler)
        self.framework.observe(self.token_hook.on.unavailable, self._on_holistic_handler)

        # database
        self.framework.observe(
            self.database_requirer.on.database_created, self._on_holistic_handler
        )
        self.framework.observe(
            self.database_requirer.on.endpoints_changed, self._on_holistic_handler
        )
        self.framework.observe(
            self.on[DATABASE_INTEGRATION_NAME].relation_broken,
            self._on_database_integration_broken,
        )

        # internal ingress
        self.framework.observe(
            self.on[INTERNAL_ROUTE_INTEGRATION_NAME].relation_joined,
            self._on_internal_ingress_joined,
        )
        self.framework.observe(
            self.on[INTERNAL_ROUTE_INTEGRATION_NAME].relation_changed,
            self._on_internal_ingress_changed,
        )
        self.framework.observe(
            self.on[INTERNAL_ROUTE_INTEGRATION_NAME].relation_broken,
            self._on_internal_ingress_changed,
        )

        # public route
        self.framework.observe(
            self.on[PUBLIC_ROUTE_INTEGRATION_NAME].relation_joined,
            self._on_public_route_changed,
        )
        self.framework.observe(
            self.on[PUBLIC_ROUTE_INTEGRATION_NAME].relation_changed,
            self._on_public_route_changed,
        )
        self.framework.observe(
            self.on[PUBLIC_ROUTE_INTEGRATION_NAME].relation_broken,
            self._on_public_route_broken,
        )

        # login-ui
        self.framework.observe(
            self.on[LOGIN_UI_INTEGRATION_NAME].relation_changed,
            self._on_holistic_handler,
        )
        self.framework.observe(
            self.on[LOGIN_UI_INTEGRATION_NAME].relation_broken,
            self._on_holistic_handler,
        )

        # hydra-endpoints
        self.framework.observe(
            self.hydra_endpoints_provider.on.ready, self._update_hydra_endpoints
        )

        # oauth
        self.framework.observe(
            self.on[OAUTH_INTEGRATION_NAME].relation_created, self._on_holistic_handler
        )
        self.framework.observe(
            self.on[OAUTH_INTEGRATION_NAME].relation_changed, self._on_holistic_handler
        )

        # tracing
        self.framework.observe(self.tracing_requirer.on.endpoint_changed, self._on_config_changed)
        self.framework.observe(self.tracing_requirer.on.endpoint_removed, self._on_config_changed)

        # resource patching
        self.framework.observe(
            self.resources_patch.on.patch_failed, self._on_resource_patch_failed
        )

        # actions
        self.framework.observe(self.on.run_migration_action, self._on_run_migration)
        self.framework.observe(
            self.on.create_oauth_client_action, self._on_create_oauth_client_action
        )
        self.framework.observe(
            self.on.get_oauth_client_info_action, self._on_get_oauth_client_info_action
        )
        self.framework.observe(
            self.on.update_oauth_client_action, self._on_update_oauth_client_action
        )
        self.framework.observe(
            self.on.delete_oauth_client_action, self._on_delete_oauth_client_action
        )
        self.framework.observe(
            self.on.list_oauth_clients_action, self._on_list_oauth_clients_action
        )
        self.framework.observe(
            self.on.revoke_oauth_client_access_tokens_action,
            self._on_revoke_oauth_client_access_tokens_action,
        )
        self.framework.observe(self.on.rotate_key_action, self._on_rotate_key_action)
        self.framework.observe(
            self.on.reconcile_oauth_clients_action, self._on_reconcile_oauth_clients_action
        )
        self.framework.observe(self.on.get_secret_keys_action, self._on_get_secret_keys_action)
        self.framework.observe(self.on.add_secret_key_action, self._on_add_secret_key_action)

    @property
    def _pebble_layer(self) -> Layer:
        tracing_data = TracingData.load(self.tracing_requirer)
        return self._pebble_service.render_pebble_layer(
            self.charm_config,
            tracing_data,
        )

    @property
    def migration_needed(self) -> bool:
        if not peer_integration_exists(self) or not database_integration_exists(self):
            return False

        database_config = DatabaseConfig.load(self.database_requirer)
        return self.peer_data[database_config.migration_version] != self._workload_service.version

    @property
    def dev_mode(self) -> bool:
        return self.charm_config["dev"]

    def _initialize_secrets(self) -> None:
        if not self.unit.is_leader():
            return

        if not (system_secrets := self.charm_config.get_system_secret()):
            self.hydra_secrets.add_secret_key(SYSTEM_SECRET, token_hex(16))
        else:
            for s in system_secrets:
                self.hydra_secrets.add_secret_key(SYSTEM_SECRET, s)

        if not (cookie_secrets := self.charm_config.get_cookie_secret()):
            self.hydra_secrets.add_secret_key(COOKIE_SECRET, token_hex(16))
        else:
            for s in cookie_secrets:
                self.hydra_secrets.add_secret_key(COOKIE_SECRET, s)

    def _on_hydra_pebble_ready(self, event: WorkloadEvent) -> None:
        self.unit.status = MaintenanceStatus("Configuring resources")
        if not container_connectivity(self):
            event.defer()
            self.unit.status = WaitingStatus("Container is not connected yet")
            return

        self._workload_service.open_port()

        service_version = self._workload_service.version
        self._workload_service.version = service_version

        self._holistic_handler(event)

    def _on_config_changed(self, event: ConfigChangedEvent) -> None:
        self.unit.status = MaintenanceStatus("Configuring resources")
        self._holistic_handler(event)
        self._update_hydra_endpoints(event)

    def _on_internal_ingress_joined(self, event: RelationJoinedEvent) -> None:
        self._on_internal_ingress_changed(event)

    def _on_internal_ingress_changed(self, event: RelationEvent) -> None:
        self.unit.status = MaintenanceStatus("Configuring resources")

        # needed due to how traefik_route lib is handling the event
        self.internal_ingress._relation = event.relation

        if not self.internal_ingress.is_ready():
            return
        if event.relation.app is None:
            # We need to defer the event as this is not handled in the holistic handler
            # TODO(nsklikas): move this to the holistic handler and remove defer
            # TODO2(nsklikas): Fix this in traefik_route lib, this is a bug and the lib should handle
            # this in the `is_ready` method, like it does for the Provider side.
            event.defer()
            return

        if self.unit.is_leader():
            internal_ingress_config = InternalIngressData.load(
                self.internal_ingress, self.charm_config.use_ingress_for_relations
            ).config
            self.internal_ingress.submit_to_traefik(internal_ingress_config)

        self._update_hydra_endpoints(event)
        self._holistic_handler(event)

    def _on_public_route_changed(self, event: RelationEvent) -> None:
        self.unit.status = MaintenanceStatus("Configuring resources")

        # needed due to how traefik_route lib is handling the event
        self.public_route._relation = event.relation

        if not self.public_route.is_ready():
            return

        if event.relation.app is None:
            # We need to defer the event as this is not handled in the holistic handler
            # TODO(nsklikas): move this to the holistic handler and remove defer
            # TODO2(nsklikas): Fix this in traefik_route lib, this is a bug and the lib should handle
            # this in the `is_ready` method, like it does for the Provider side.
            event.defer()
            return

        if self.unit.is_leader():
            public_route_config = PublicRouteData.load(self.public_route).config
            self.public_route.submit_to_traefik(public_route_config)

        self._holistic_handler(event)
        self._update_hydra_endpoints(event)

    def _on_public_route_broken(self, event: RelationBrokenEvent) -> None:
        self.unit.status = MaintenanceStatus("Configuring resources")

        # needed due to how traefik_route lib is handling the event
        self.public_route._relation = event.relation

        self._holistic_handler(event)

    def _resource_reqs_from_config(self) -> ResourceRequirements:
        limits = {"cpu": self.model.config.get("cpu"), "memory": self.model.config.get("memory")}
        requests = {"cpu": "100m", "memory": "200Mi"}
        return adjust_resource_requirements(limits, requests, adhere_to_requests=True)

    def _on_database_integration_broken(self, event: RelationBrokenEvent) -> None:
        self.unit.status = MaintenanceStatus("Configuring resources")
        self._holistic_handler(event)
        try:
            self._pebble_service.stop()
        except PebbleServiceError as e:
            logger.error(f"Failed to stop the service, please check the container logs: {e}")

    def _update_oauth_provider_info(self) -> None:
        """Publish Hydra's OIDC endpoints to every `oauth` integration.

        Assumes the public route is ready. Every caller reaches this past a
        `public_route_is_ready` check, so the guard below should never fire.
        """
        if not (public_url := PublicRouteData.load(self.public_route).url):
            logger.info("Public route URL is not available, skipping the provider info update")
            return

        internal_endpoints = InternalIngressData.load(
            self.internal_ingress, self.charm_config.use_ingress_for_relations
        )
        hook_data = HydraHookData.load(self.token_hook)
        groups_claim = "groups" if hook_data.is_ready and "groups" in hook_data.claims else None
        self.oauth_provider.set_provider_info_in_relation_data(
            issuer_url=str(public_url),
            authorization_endpoint=str(public_url / "oauth2/auth"),
            token_endpoint=str(public_url / "oauth2/token"),
            introspection_endpoint=str(
                internal_endpoints.admin_endpoint / "admin/oauth2/introspect"
            ),
            userinfo_endpoint=str(public_url / "userinfo"),
            jwks_endpoint=str(public_url / ".well-known/jwks.json"),
            scope=" ".join(DEFAULT_OAUTH_SCOPES),
            groups=groups_claim,
            jwt_access_token=self.config.get("jwt_access_tokens", True),
        )

    def _reconcile_oauth_clients(self, force: bool = False) -> list[int]:
        if not peer_integration_exists(self):
            logger.info("Peer integration is missing, skipping the OAuth client reconciliation")
            return []

        if not self._workload_service.is_running():
            logger.info("Hydra service is not running, skipping the OAuth client reconciliation")
            return []

        return self._oauth_reconciler.reconcile(force)

    def _update_hydra_endpoints(self, event: EventBase) -> None:
        internal_endpoints = InternalIngressData.load(
            self.internal_ingress, self.charm_config.use_ingress_for_relations
        )
        self.hydra_endpoints_provider.send_endpoint_relation_data(
            str(internal_endpoints.admin_endpoint),
            str(internal_endpoints.public_endpoint),
        )

    def _on_resource_patch_failed(self, event: K8sResourcePatchFailedEvent) -> None:
        logger.error(f"Failed to patch resource constraints: {event.message}")

    @cached_property
    def _schema_state(self) -> SchemaState | None:
        """The state of the database schema, checked at most once per charm run.

        It is asked from the database each time, and never stored. None means that it
        could not be determined.
        """
        try:
            return self._cli.migration_status(DatabaseConfig.load(self.database_requirer).dsn)
        except MigrationError:
            return None

    def _is_newer_than_workload(self, recorded_version: object) -> bool:
        return isinstance(recorded_version, str) and is_newer_version(
            recorded_version, than=self._workload_service.version
        )

    def _workload_is_older_than_schema(self) -> bool:
        """Whether a newer workload was the last one to migrate this database.

        The older workload cannot see the newer migrations, so to it the schema looks
        up to date. The record of this integration says which workload came last.
        Without one, the record of the most recent earlier integration does, unless
        the database is fresh: charmed PostgreSQL keeps the database across integrations.
        """
        database_config = DatabaseConfig.load(self.database_requirer)
        if recorded_version := self.peer_data[database_config.migration_version]:
            return self._is_newer_than_workload(recorded_version)

        if not (versions := self.peer_data.migration_versions()):
            return False

        return (
            self._is_newer_than_workload(versions[max(versions)])
            and self._schema_state is SchemaState.UP_TO_DATE
        )

    def _reconcile_migration(self) -> None:
        """Bring the migration record in line with the database schema.

        The database outlives the integration: charmed PostgreSQL keeps it when the
        integration is removed, so a new integration can point at an existing schema.
        Only a fresh database is migrated automatically. The `run-migration` action is
        required for a schema upgrade, for a first migration that was interrupted
        part-way (it looks like a schema upgrade), and for a workload older than the
        one that last migrated the database.
        """
        if not (workload_version := self._workload_service.version):
            logger.info("Workload version is unknown, skipping the migration check")
            return

        if self._workload_is_older_than_schema():
            logger.info(
                "The database was migrated by a workload newer than %s. Run the "
                "run-migration action to use it with the older workload",
                workload_version,
            )
            return

        if self._schema_state is None:
            logger.warning(
                "Failed to check the database schema, the check is retried on the next event"
            )
            return

        if self._schema_state is SchemaState.UPGRADE_PENDING:
            logger.info(
                "The database schema is partially migrated: an upgrade is pending or an "
                "earlier migration was interrupted. Run the run-migration action"
            )
            return

        database_config = DatabaseConfig.load(self.database_requirer)
        if self._schema_state is SchemaState.FRESH:
            if self._migration_attempted:
                return

            self._migration_attempted = True
            try:
                self._cli.migrate(database_config.dsn)
            except MigrationError:
                logger.error(
                    "Automatic migration failed. It is retried on the next event only if no "
                    "migration was applied, otherwise run the run-migration action"
                )
                # The failed run may have applied some migrations, so ask again
                del self._schema_state
                return

        self.peer_data[database_config.migration_version] = workload_version

    def _migration_status(self) -> StatusBase:
        """The status of a unit whose database migration is not recorded yet.

        Only the leader asks the database, and only when nothing else holds the unit
        back; the others wait for the leader.
        """
        if not self._workload_service.version:
            return WaitingStatus("Waiting for the workload version")

        if not self.unit.is_leader():
            return WaitingStatus("Waiting for leader unit to run the migration")

        if not all(condition(self) for condition in NOOP_CONDITIONS):
            return WaitingStatus("Waiting for database migration")

        if self._workload_is_older_than_schema():
            return WaitingStatus(
                "Database schema is newer than the workload, "
                "run the `run-migration` action if this is a rollback"
            )

        if self._schema_state is SchemaState.UPGRADE_PENDING:
            return BlockedStatus(
                "Database schema upgrade is pending, run the `run-migration` action"
            )

        return WaitingStatus("Waiting for database migration")

    def _service_is_expected(self) -> bool:
        """Whether the workload service should be running.

        The charm does not start it, and stops it, while something it needs is missing.
        """
        return all(condition(self) for condition in NOOP_CONDITIONS) and not self.migration_needed

    def _on_holistic_handler(self, event: EventBase) -> None:
        """Centralized handler for most events.

        This method is called by most event handlers to centralize the logic for handling.
        It defers the logic to the `_holistic_handler` method. The reason for this indirection
        is to make unit testing easier (we can't mock a handler method directly).
        """
        self.unit.status = MaintenanceStatus("Configuring resources")
        self._holistic_handler(event)

    def _holistic_handler(self, event: EventBase) -> None:
        if not self.hydra_secrets.is_ready:
            self._initialize_secrets()

        if not all(condition(self) for condition in NOOP_CONDITIONS):
            return

        if self.unit.is_leader() and self.migration_needed:
            self._reconcile_migration()

        if self.migration_needed:
            return

        if not self._replan_workload():
            return

        self._update_oauth_provider_info()
        self._oauth_reconciler.garbage_collect()
        self._reconcile_oauth_clients()

    def _replan_workload(self) -> bool:
        """Render Hydra config and replan the Pebble service, setting `_plan_failed` on error."""
        if not self.charm_config.rotation_grace_period_is_valid:
            return False

        config_file = ConfigFile.from_sources(
            self.hydra_secrets,
            self.charm_config,
            DatabaseConfig.load(self.database_requirer),
            LoginUIEndpointData.load(self.login_ui_requirer),
            PublicRouteData.load(self.public_route),
            HydraHookData.load(self.token_hook),
        )

        try:
            self._pebble_service.plan(self._pebble_layer, config_file)
        except PebbleServiceError as e:
            logger.error(f"Failed to start the service, please check the container logs: {e}")
            self._plan_failed = True
            return False
        return True

    def _on_pebble_check_failed(self, event: PebbleCheckFailedEvent) -> None:
        if event.info.name == PEBBLE_READY_CHECK_NAME:
            logger.warning("The service is not running")

    def _on_pebble_check_recovered(self, event: PebbleCheckRecoveredEvent) -> None:
        if event.info.name == PEBBLE_READY_CHECK_NAME:
            logger.info("The service is online again")
        self._holistic_handler(event)

    def _on_collect_status(self, event: CollectStatusEvent) -> None:  # noqa: C901
        if not self.charm_config.rotation_grace_period_is_valid:
            event.add_status(
                BlockedStatus("refresh_token_rotation_grace_period must be 0 to 300 seconds")
            )

        if not (can_connect := container_connectivity(self)):
            event.add_status(WaitingStatus("Container is not connected yet"))

        if not peer_integration_exists(self):
            event.add_status(WaitingStatus(f"Missing integration {PEER_INTEGRATION_NAME}"))

        if not database_integration_exists(self):
            event.add_status(BlockedStatus(f"Missing integration {DATABASE_INTEGRATION_NAME}"))

        if not public_route_integration_exists(self):
            event.add_status(
                BlockedStatus(f"Missing required relation with {PUBLIC_ROUTE_INTEGRATION_NAME}")
            )

        if not login_ui_integration_exists(self):
            event.add_status(
                BlockedStatus(f"Missing required relation with {LOGIN_UI_INTEGRATION_NAME}")
            )

        if not public_route_is_ready(self):
            event.add_status(WaitingStatus("Waiting for ingress to be ready"))

        if public_route_is_ready(self) and not public_route_is_secure(self):
            event.add_status(
                BlockedStatus(
                    "Requires a secure (HTTPS) public ingress. "
                    "Either enable HTTPS on public ingress or set 'dev' config to true for local development."
                )
            )

        if not login_ui_is_ready(self):
            event.add_status(WaitingStatus("Waiting for login UI to be ready"))

        if not database_resource_is_created(self):
            event.add_status(WaitingStatus("Waiting for database creation"))

        if can_connect and not migration_is_ready(self):
            event.add_status(self._migration_status())

        if not secrets_is_ready(self):
            event.add_status(WaitingStatus("Waiting for secrets creation"))

        event.add_status(self.resources_patch.get_status())

        # A service that the charm keeps stopped fails its checks without having crashed
        if self._plan_failed or (
            self._service_is_expected() and self._workload_service.is_failing()
        ):
            event.add_status(
                BlockedStatus(
                    f"Failed to start the service, please check the {WORKLOAD_CONTAINER} container logs"
                )
            )

        event.add_status(ActiveStatus())

    def _on_run_migration(self, event: ActionEvent) -> None:
        if not self.unit.is_leader():
            event.fail("Only the leader unit can run the database migration")
            return

        if not container_connectivity(self):
            event.fail("Container is not connected yet")
            return

        if not peer_integration_exists(self):
            event.fail("Peer integration is not ready yet")
            return

        # The version is what gets recorded, and an empty record would pass for a migration
        if not self._workload_service.version:
            event.fail("Failed to get the workload version, please try again")
            return

        event.log("Start migrating the database")

        timeout = float(event.params.get("timeout", 120))
        try:
            self._cli.migrate(dsn=DatabaseConfig.load(self.database_requirer).dsn, timeout=timeout)
        except MigrationError as err:
            event.fail(f"Database migration failed: {err}")
            return
        else:
            event.log("Successfully migrated the database")

        migration_version = DatabaseConfig.load(self.database_requirer).migration_version
        self.peer_data[migration_version] = self._workload_service.version
        event.log("Successfully updated migration version")

        self._holistic_handler(event)

    def _on_create_oauth_client_action(self, event: ActionEvent) -> None:
        if not self._workload_service.is_running():
            event.fail("Service is not ready. Please re-run the action when the charm is active")
            return

        oauth_client = OAuthClient(**event.params)
        if not (created_client := self._cli.create_oauth_client(oauth_client)):
            event.fail("Failed to create the OAuth client. Please check the juju logs")
            return

        event.set_results(created_client.model_dump(by_alias=True, exclude_none=True))

    def _on_get_oauth_client_info_action(self, event: ActionEvent) -> None:
        if not self._workload_service.is_running():
            event.fail("Service is not ready. Please re-run the action when the charm is active")
            return

        client_id = event.params["client-id"]
        try:
            oauth_client = self._cli.get_oauth_client(client_id)
        except ClientDoesNotExistError:
            event.fail(f"The OAuth client {client_id} does not exist")
            return

        if not oauth_client:
            event.fail("Failed to get the OAuth client. Please check the juju logs")
            return

        event.set_results(oauth_client.model_dump(by_alias=True, exclude_none=True))

    def _on_update_oauth_client_action(self, event: ActionEvent) -> None:
        if not self._workload_service.is_running():
            event.fail("Service is not ready. Please re-run the action when the charm is active")
            return

        client_id = event.params["client-id"]
        try:
            oauth_client = self._cli.get_oauth_client(client_id)
        except ClientDoesNotExistError:
            event.fail(f"The OAuth client {client_id} does not exist")
            return

        if not oauth_client:
            event.fail(f"Failed to get the OAuth client {client_id}. Please check the juju logs")
            return

        if oauth_client.managed_by_integration:
            event.fail(
                f"Cannot update the OAuth client {client_id} because it's managed by an `oauth` integration"
            )
            return

        oauth_client = OAuthClient(**{
            **oauth_client.model_dump(by_alias=True, exclude_none=True),
            **event.params,
        })
        if not (updated_oauth_client := self._cli.update_oauth_client(oauth_client)):
            event.fail(
                f"Failed to update the OAuth client {client_id}. Please check the juju logs"
            )
            return

        event.log(f"Successfully updated the OAuth client {client_id}")
        event.set_results(updated_oauth_client.model_dump(by_alias=True, exclude_none=True))

    def _on_delete_oauth_client_action(self, event: ActionEvent) -> None:
        if not self._workload_service.is_running():
            event.fail("Service is not ready. Please re-run the action when the charm is active")
            return

        client_id = event.params["client-id"]
        try:
            oauth_client = self._cli.get_oauth_client(client_id)
        except ClientDoesNotExistError:
            event.fail(f"The OAuth client {client_id} does not exist")
            return

        if not oauth_client:
            event.fail(f"Failed to get the OAuth client {client_id}. Please check the juju logs")
            return

        if oauth_client.managed_by_integration:
            event.fail(
                f"Cannot delete the OAuth client {client_id} because it's managed by an `oauth` integration. "
                f"Please remove the integration first to delete it."
            )
            return

        if not (res := self._cli.delete_oauth_client(client_id)):
            event.fail(
                f"Failed to delete the OAuth client {client_id}. Please check the juju logs"
            )

        event.log(f"Successfully deleted the OAuth client {client_id}")
        event.set_results({"client-id": res})

    def _on_list_oauth_clients_action(self, event: ActionEvent) -> None:
        if not self._workload_service.is_running():
            event.fail("Service is not ready. Please re-run the action when the charm is active")
            return

        retriever = OAuthClientRetriever(self._cli, self.charm_dir, self.unit.name)
        try:
            results = retriever.run(event.params)
            event.set_results(results)
        except OAuthClientListingError as err:
            event.fail(str(err))
        except OSError:
            event.fail(
                "Failed to return OAuth client results. Try a smaller page-size or export=json"
            )

    def _on_revoke_oauth_client_access_tokens_action(self, event: ActionEvent) -> None:
        if not self._workload_service.is_running():
            event.fail("Service is not ready. Please re-run the action when the charm is active")
            return

        client_id = event.params["client-id"]
        if not (res := self._cli.delete_oauth_client_access_tokens(client_id)):
            event.fail(
                f"Failed to revoke the access tokens of the OAuth client {client_id}. Please check juju logs"
            )
            return

        event.log(f"Successfully revoked the access tokens of the OAuth client {client_id}")
        event.set_results({"client-id": res})

    def _on_rotate_key_action(self, event: ActionEvent) -> None:
        if not self._workload_service.is_running():
            event.fail("Service is not ready. Please re-run the action when the charm is active")
            return

        if not (jwk_id := self._cli.create_jwk(algorithm=event.params["algorithm"])):
            event.fail("Failed to rotate the JWK. Please check the juju logs")
            return

        event.log("Successfully rotated the JWK")
        event.set_results({"new-key-id": jwk_id})

    def _on_reconcile_oauth_clients_action(self, event: ActionEvent) -> None:
        if not self.unit.is_leader():
            event.fail("You need to run this action from the leader unit")
            return

        if not self._workload_service.is_running():
            event.fail("Service is not ready. Please re-run the action when the charm is active")
            return

        if not peer_integration_exists(self):
            event.fail("Peer integration is not ready yet")
            return

        deleted = self._oauth_reconciler.garbage_collect()
        event.log(f"Successfully deleted {deleted} clients")

        # Publishing credentials into a databag that carries no provider info yet leaves it
        # failing the provider schema, which errors the next oauth hook on both sides of the
        # integration. Deleting clients needs no provider info, hence the guard sits here.
        if self.model.relations[OAUTH_INTEGRATION_NAME] and not public_route_is_ready(self):
            event.fail("Public route is not ready. Please re-run the action once it is")
            return

        self._update_oauth_provider_info()

        if failed := self._reconcile_oauth_clients(force=True):
            event.fail(f"Failed to reconcile the oauth integrations: {sorted(failed)}")
            return

        event.log("Successfully reconciled the OAuth clients of the oauth integrations")

    def _on_get_secret_keys_action(self, event: ActionEvent) -> None:
        if not peer_integration_exists(self):
            event.fail("Peer integration is not ready yet")
            return

        if not self.hydra_secrets.is_ready:
            event.fail("Juju secrets are not ready yet")
            return

        keys = self.hydra_secrets.get_secret_keys(event.params["type"])

        event.log(f"Successfully fetched the `{event.params['type']}` keys")
        event.set_results({event.params["type"]: json.dumps(keys)})

    def _on_add_secret_key_action(self, event: ActionEvent) -> None:
        if not self.unit.is_leader():
            event.fail("This action must be run from the leader unit")
            return

        if not peer_integration_exists(self):
            event.fail("Peer integration is not ready yet")
            return

        if not self.hydra_secrets.is_ready:
            event.fail("Juju secrets are not ready yet")
            return

        if len(event.params["key"]) < 16:
            event.fail("Key must have >16 characters")
            return

        if not isinstance(event.params["key"], str):
            event.fail("Key must be string")
            return

        self.hydra_secrets.add_secret_key(event.params["type"], event.params["key"])
        rev = self.peer_data[SECRETS_REVISION]
        self.peer_data[SECRETS_REVISION] = (rev if type(rev) is int else 0) + 1

        if not self._service_is_expected():
            event.log(
                f"Stored the `{event.params['type']}` key, "
                "but the service is not ready to replan yet"
            )
            return

        if not self._replan_workload():
            event.fail(
                f"Stored the `{event.params['type']}` key, "
                "but failed to replan the workload service"
            )
            return

        event.log(f"Successfully set the `{event.params['type']}` key")


if __name__ == "__main__":
    main(HydraCharm)
