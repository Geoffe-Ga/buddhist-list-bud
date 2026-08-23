"""Security regression tests for ``docker-compose.yml``.

These tests exist because the compose file once published MongoDB on every
host interface with authentication disabled, turning a local dev database into
an open, writable service on whatever network the laptop joined. The fix is a
single ``127.0.0.1:`` prefix and an ``--auth`` flag -- both one line each, and
therefore easy to lose in a merge.

Assertions run against the *parsed* YAML rather than the raw text, so a
reformatted-but-still-insecure compose file cannot slip past a grep.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

COMPOSE_PATH = Path(__file__).resolve().parent.parent / "docker-compose.yml"

#: Host addresses that are not reachable from off the machine.
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "[::1]", "localhost"})


def load_compose() -> dict[str, Any]:
    """Parse ``docker-compose.yml`` into a dictionary.

    Returns:
        The parsed compose document.
    """
    with COMPOSE_PATH.open(encoding="utf-8") as handle:
        parsed: dict[str, Any] = yaml.safe_load(handle)
    return parsed


def iter_port_entries() -> list[tuple[str, Any]]:
    """Collect every published port declared by every service.

    Returns:
        A list of ``(service_name, port_entry)`` pairs. ``port_entry`` is
        whichever form the compose file used -- short string or long mapping.
    """
    compose = load_compose()
    entries: list[tuple[str, Any]] = []
    for service_name, service in compose.get("services", {}).items():
        for entry in service.get("ports", []) or []:
            entries.append((service_name, entry))
    return entries


def host_ip_of(entry: Any) -> str | None:
    """Extract the host interface a published port binds to.

    Handles both compose port syntaxes::

        "127.0.0.1:27017:27017"                      # short
        {"host_ip": "127.0.0.1", "published": 27017} # long

    Args:
        entry: A single item from a service's ``ports`` list.

    Returns:
        The host IP as written, or ``None`` when the entry names no interface
        (which Docker resolves to every interface).
    """
    if isinstance(entry, dict):
        host_ip = entry.get("host_ip")
        return str(host_ip) if host_ip is not None else None

    # Short syntax: [HOST_IP:][HOST_PORT:]CONTAINER_PORT. Splitting from the
    # right keeps bracketed IPv6 literals such as "[::1]" intact.
    parts = str(entry).rsplit(":", 2)
    return parts[0] if len(parts) == 3 else None


def is_loopback(host_ip: str | None) -> bool:
    """Report whether a host IP is unreachable from other machines.

    Args:
        host_ip: The host interface, or ``None`` for "every interface".

    Returns:
        ``True`` if traffic to this address cannot originate off-host.
    """
    if host_ip is None:
        return False
    return host_ip in LOOPBACK_HOSTS or host_ip.startswith("127.")


def test_compose_file_exists() -> None:
    """The compose file must be present for the other tests to mean anything."""
    assert COMPOSE_PATH.is_file(), f"missing compose file at {COMPOSE_PATH}"


def test_at_least_one_port_is_published() -> None:
    """Guard against the port assertions passing vacuously.

    If the ``ports`` block is ever deleted wholesale, the loopback test below
    would iterate over nothing and pass while proving nothing. This test makes
    that situation visible instead.
    """
    assert iter_port_entries(), (
        "no published ports found in docker-compose.yml -- if this is "
        "intentional, delete this test along with the ports block"
    )


@pytest.mark.parametrize(("service", "entry"), iter_port_entries())
def test_published_ports_bind_loopback_only(service: str, entry: Any) -> None:
    """Every published port must bind to loopback, never to all interfaces.

    Args:
        service: Name of the compose service declaring the port.
        entry: The port entry as written in the compose file.
    """
    host_ip = host_ip_of(entry)
    assert is_loopback(host_ip), (
        f"service {service!r} publishes port {entry!r} on "
        f"{host_ip or 'all interfaces (0.0.0.0)'}. Prefix the mapping with "
        f"'127.0.0.1:' so the port is not reachable from the network."
    )


def test_mongodb_requires_authentication() -> None:
    """MongoDB must start with ``--auth``.

    ``MONGO_INITDB_ROOT_USERNAME``/``PASSWORD`` alone are not enough: they are
    honoured only when the data directory is empty, so an already-initialised
    volume would silently keep running unauthenticated without this flag.
    """
    mongodb = load_compose()["services"]["mongodb"]
    command = mongodb.get("command", [])
    assert "--auth" in command, (
        "mongodb service must run with '--auth'; found command "
        f"{command!r}. Without it an existing data volume starts "
        "unauthenticated regardless of MONGO_INITDB_* variables."
    )


def test_mongodb_credentials_are_not_hardcoded() -> None:
    """Root credentials must come from the environment, never from the file."""
    environment = load_compose()["services"]["mongodb"].get("environment", {})
    for key in ("MONGO_INITDB_ROOT_USERNAME", "MONGO_INITDB_ROOT_PASSWORD"):
        value = str(environment.get(key, ""))
        assert value.startswith("${"), (
            f"{key} must interpolate from .env (e.g. '${{{key}}}'), "
            f"got {value!r} -- credentials do not belong in a tracked file."
        )
