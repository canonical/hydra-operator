# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

from unittest.mock import MagicMock

import pytest

from utils import is_newer_version, public_path_prefix_is_valid


@pytest.mark.parametrize(
    "version, than, expected",
    [
        ("v26.2.0", "v25.4.0", True),
        ("v2.10.0", "v2.9.0", True),
        ("v1.0.1", "v1.0.0", True),
        ("v1.0.0", "v1.0.0", False),
        ("v25.4.0", "v26.2.0", False),
        ("", "v1.0.0", False),
        ("unknown", "v1.0.0", False),
        ("v1.0.0", "", False),
    ],
)
def test_is_newer_version(version: str, than: str, expected: bool) -> None:
    assert is_newer_version(version, than) is expected


@pytest.mark.parametrize("prefix, expected", [("", True), ("/a_1-b/c", True), ("/s s", False)])
def test_public_path_prefix_is_valid(prefix: str, expected: bool) -> None:
    charm = MagicMock()
    charm.charm_config.public_path_prefix = prefix

    assert public_path_prefix_is_valid(charm) is expected
