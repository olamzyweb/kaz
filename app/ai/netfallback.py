"""Reach a host whose DNS-assigned addresses are unreachable on this network, via another working address.

Seen on this laptop's hotspot: generativelanguage.googleapis.com resolves to 172.217.x.4, which black-holes the TLS
handshake, while Google's other front ends (e.g. what www.google.com resolves to) serve the same hostname fine.
TLS server-name and certificate verification stay on the REAL hostname, so this is only a routing workaround.
"""
from __future__ import annotations
import logging
import socket
import time
from urllib.parse import urlsplit

import httpx

logger = logging.getLogger("kaz-ai.net")
CONNECT_FAILURES = (httpx.ConnectTimeout, httpx.ConnectError)
_pinned: dict[str, tuple[str, float]] = {}   # host -> (ip, expires_at)

def _resolve_v4(name: str) -> list[str]:
    try:
        return sorted({ai[4][0] for ai in socket.getaddrinfo(name, 443, socket.AF_INET, socket.SOCK_STREAM)})
    except OSError:
        return []

async def request_with_fallback(client: httpx.AsyncClient, method: str, url: str, via_hosts: list[str] | None = None, **kwargs) -> httpx.Response:
    """Normal request first; on a connect failure retry through addresses of `via_hosts` (cached once one works)."""
    parts = urlsplit(url)
    host = parts.hostname or ""
    via_hosts = via_hosts or []

    def pinned_request(ip: str):
        headers = dict(kwargs.get("headers") or {})
        headers["Host"] = host
        pinned_url = url.replace(f"//{parts.netloc}", f"//{ip}", 1)
        ext = dict(kwargs.get("extensions") or {})
        ext["sni_hostname"] = host
        return client.request(method, pinned_url, **{**kwargs, "headers": headers, "extensions": ext})

    cached = _pinned.get(host)
    if cached and cached[1] > time.time():
        try:
            return await pinned_request(cached[0])
        except CONNECT_FAILURES:
            _pinned.pop(host, None)

    try:
        return await client.request(method, url, **kwargs)
    except CONNECT_FAILURES as first_error:
        if not via_hosts:
            raise
        candidates: list[str] = []
        for h in via_hosts:
            candidates += [ip for ip in _resolve_v4(h) if ip not in candidates]
        for ip in candidates[:6]:
            try:
                resp = await pinned_request(ip)
                _pinned[host] = (ip, time.time() + 3600)
                logger.warning(f"{host} unreachable via DNS address; using {ip} instead (TLS still verified for {host})")
                return resp
            except CONNECT_FAILURES:
                continue
        raise first_error
