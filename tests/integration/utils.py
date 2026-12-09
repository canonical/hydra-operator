# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import platform
from contextlib import contextmanager
from typing import Callable, Iterator

import jubilant
import pytest
import yaml
from integration.constants import HYDRA_APP
from tenacity import retry, stop_after_attempt, wait_exponential

StatusPredicate = Callable[[jubilant.Status], bool]


def juju_model_factory(model_name: str) -> jubilant.Juju:
    juju = jubilant.Juju()
    try:
        juju.add_model(model_name, config={"logging-config": "<root>=INFO"})
    except jubilant.CLIError as e:
        if "already exists" not in e.stderr:
            raise

    juju.model = model_name

    # Set model constraints dynamically based on native host architecture
    arch_map = {
        "aarch64": "arm64",
        "arm64": "arm64",
        "x86_64": "amd64",
        "amd64": "amd64",
    }
    host_arch = arch_map.get(platform.machine().lower(), "amd64")
    juju.cli("set-model-constraints", f"arch={host_arch}")

    return juju


def get_unit_data(model: jubilant.Juju, unit_name: str) -> dict:
    """Get the data for a given unit."""
    stdout = model.cli("show-unit", unit_name)
    cmd_output = yaml.safe_load(stdout)
    return cmd_output[unit_name]


def get_integration_data(
    juju: jubilant.Juju, app_name: str, integration_name: str, unit_num: int = 0
) -> dict | None:
    """Get the integration data for a given integration."""
    data = get_unit_data(juju, f"{app_name}/{unit_num}")
    return next(
        (
            integration
            for integration in data["relation-info"]
            if integration["endpoint"] == integration_name
        ),
        None,
    )


def get_app_integration_data(
    model: jubilant.Juju,
    app_name: str,
    integration_name: str,
    unit_num: int = 0,
) -> dict | None:
    """Get the application data for a given integration."""
    data = get_integration_data(model, app_name, integration_name, unit_num)
    if not data:
        return None
    version = model.cli("version", include_model=False).strip()
    if version.startswith("4."):
        related_units = data.get("related-units", {})
        remote_unit = next(
            (u for u in related_units if not u.startswith(f"{app_name}/")),
            None,
        )
        if remote_unit:
            remote_data = get_unit_data(model, remote_unit)
            rel = next(
                (
                    r
                    for r in remote_data.get("relation-info", [])
                    if r["relation-id"] == data["relation-id"]
                ),
                None,
            )
            return rel["application-data"] if rel else None
    return data["application-data"]


def get_unit_address(juju: jubilant.Juju, app_name: str, unit_num: int = 0) -> str:
    """Get the address of a given unit."""
    data = get_unit_data(juju, f"{app_name}/{unit_num}")
    return data["address"]


@contextmanager
def remove_integration(
    juju: jubilant.Juju, /, remote_app_name: str, integration_name: str
) -> Iterator[None]:
    """Temporarily remove an integration from the application.

    Integration is restored after the context is exited.
    """

    # The pre-existing integration instance can still be "dying" when the `finally` block
    # is called, so `tenacity.retry` is used here to capture the `jubilant.CLIError`
    # and re-run `juju integrate ...` until the previous integration instance has finished dying.
    @retry(
        wait=wait_exponential(multiplier=2, min=1, max=30),
        stop=stop_after_attempt(10),
        reraise=True,
    )
    def _reintegrate() -> None:
        juju.integrate(f"{HYDRA_APP}:{integration_name}", remote_app_name)

    juju.remove_relation(f"{HYDRA_APP}:{integration_name}", remote_app_name)
    try:
        yield
    finally:
        _reintegrate()


def all_active(*apps: str) -> StatusPredicate:
    return lambda status: jubilant.all_active(status, *apps)


def all_active_and_idle(*apps: str) -> StatusPredicate:
    return lambda status: (
        jubilant.all_active(status, *apps) and jubilant.all_agents_idle(status, *apps)
    )


def is_juju_4(juju: jubilant.Juju) -> bool:
    """Return True if the Juju model/controller version is 4.x."""
    return juju.status().model.version.startswith("4.")


def skip_if_juju_4_action_bug(juju: jubilant.Juju) -> None:
    """Skip tests blocked by juju/juju#23821 on Juju 4.0."""
    if is_juju_4(juju):
        pytest.skip(
            "Blocked by juju/juju#23821: array action parameters fail schema validation on Juju 4.0"
        )


def all_blocked(*apps: str) -> StatusPredicate:
    return lambda status: jubilant.all_blocked(status, *apps)


def all_waiting(*apps: str) -> StatusPredicate:
    return lambda status: jubilant.all_waiting(status, *apps)


def all_maintenance(*apps: str) -> StatusPredicate:
    return lambda status: jubilant.all_maintenance(status, *apps)


def any_error(*apps: str) -> StatusPredicate:
    return lambda status: jubilant.any_error(status, *apps)


def is_active(app: str) -> StatusPredicate:
    return lambda status: status.apps[app].is_active


def is_blocked(app: str) -> StatusPredicate:
    return lambda status: status.apps[app].is_blocked


def unit_number(app: str, expected_num: int) -> StatusPredicate:
    return lambda status: len(status.apps[app].units) == expected_num


def and_(*predicates: StatusPredicate) -> StatusPredicate:
    return lambda status: all(predicate(status) for predicate in predicates)


def or_(*predicates: StatusPredicate) -> StatusPredicate:
    return lambda status: any(predicate(status) for predicate in predicates)
