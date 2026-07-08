from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit, quote
import os

_VALID_SCHEMES = {"http", "https", "socks5", "socks5h"}


@dataclass
class ProxyConfig:
    http: str = ""
    https: str = ""

    def url(self) -> str:
        return self.http if self.http else self.https


def _first_env(*keys: str) -> str:
    for k in keys:
        v = os.environ.get(k, "")
        if v:
            return v
    return ""


def proxy_from_env() -> ProxyConfig:
    return ProxyConfig(
        http=_first_env("HTTP_PROXY", "http_proxy"),
        https=_first_env("HTTPS_PROXY", "https_proxy"),
    )


def _check_scheme(scheme: str) -> None:
    if scheme.lower() not in _VALID_SCHEMES:
        raise ValueError(f"unsupported proxy scheme {scheme!r} (use http, https or socks5)")


def _assemble(scheme: str, host: str, port: str, user: str, password: str) -> str:
    _check_scheme(scheme)
    if not host or not port:
        raise ValueError("invalid proxy: missing host or port")
    auth = ""
    if user:
        auth = f"{quote(user, safe='')}:{quote(password, safe='')}@"
    return f"{scheme}://{auth}{host}:{port}"


def _build_from_url(raw: str) -> str:
    parts = urlsplit(raw)
    _check_scheme(parts.scheme)
    if not parts.hostname:
        raise ValueError(f"invalid proxy {raw!r}: missing host:port")
    return urlunsplit(parts)


def normalize_proxy(raw: str) -> str:
    raw = raw.strip()
    if not raw:
        return ""

    if "://" in raw:
        return _build_from_url(raw)

    if "@" in raw:
        return _build_from_url("http://" + raw)

    if raw.count(":") == 1:
        host, port = raw.split(":", 1)
        return _assemble("http", host, port, "", "")

    parts = raw.split(":", 3)
    if len(parts) < 4:
        raise ValueError(f"invalid proxy {raw!r}: expected host:port or host:port:user:pass")
    host, port, user, password = parts
    return _assemble("http", host, port, user, password)


def parse_proxy(raw: str) -> ProxyConfig:
    normalized = normalize_proxy(raw)
    if not normalized:
        return ProxyConfig()
    return ProxyConfig(http=normalized, https=normalized)
