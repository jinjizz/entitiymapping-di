"""Outbound guard for URLs an administrator types into the console.

Letting a form point a server at any URL is a server-side request forgery risk: ``http://169.254.169.254`` reads
cloud credentials, ``http://postgres:5432`` probes the private network. Every console-supplied URL passes here
before a connection is made:

    scheme      http or https only (https only for public hosts when EGRESS_REQUIRE_HTTPS)
    link-local  169.254.0.0/16, fe80::/10 and the metadata hosts: always refused
    private     loopback, RFC 1918, unique-local, reserved: refused unless the host is in EGRESS_PRIVATE_HOSTS
    public      allowed

The check resolves the host; a later DNS change could still point elsewhere (rebinding), so production also
needs network egress rules. This is the application's half of that control.
"""

import ipaddress
import socket
from urllib.parse import urlsplit

from propdocs_connectors.config import CONNECTOR_SETTINGS
from propdocs_connectors.errors import SourceError

METADATA_HOSTS = frozenset({"metadata.google.internal", "metadata", "169.254.169.254", "fd00:ec2::254"})


def check_url(url: str) -> str:
    """Return ``url`` if the connectors service may call it; raise SourceError saying why not."""
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not host:
        raise SourceError("server URL must be an http(s) URL with a host")
    if host in METADATA_HOSTS:
        raise SourceError("cloud metadata endpoints are never reachable from connectors")
    addresses = _resolve(host)
    if any(a.is_link_local for a in addresses):
        raise SourceError(f"{host} resolves to a link-local address; refused")
    private = any(a.is_private or a.is_loopback or a.is_reserved or a.is_unspecified for a in addresses)
    if private and host not in {h.lower() for h in CONNECTOR_SETTINGS.EGRESS_PRIVATE_HOSTS}:
        raise SourceError(f"{host} is on a private network; add it to PDR_EGRESS_PRIVATE_HOSTS to allow it")
    if not private and parts.scheme != "https" and CONNECTOR_SETTINGS.EGRESS_REQUIRE_HTTPS:
        raise SourceError("public servers must use https")
    return url.strip()


def _resolve(host: str) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    try:
        return [ipaddress.ip_address(host)]
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise SourceError(f"cannot resolve {host}") from exc
    return [ipaddress.ip_address(info[4][0].split("%")[0]) for info in infos]
