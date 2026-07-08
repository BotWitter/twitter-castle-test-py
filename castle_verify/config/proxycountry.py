# castle_verify/config/proxycountry.py
import re
import secrets

_PROXY_COUNTRY_RE = re.compile(r"-country-[a-zA-Z]{2}")
_PROXY_SESSION_RE = re.compile(r"-session-[A-Za-z0-9]+")
_PROXY_ROTATING_RE = re.compile(r"-type-|-country-|-lifetime-")
_PROXY_USERPASS_RE = re.compile(r"^([a-z]+://)([^:@]+)(:[^@]*@)")

_SESSION_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"


def apply_country_to_proxy(proxy_url: str, country: str) -> str:
    if not proxy_url or not country:
        return proxy_url
    cc = country.lower()
    return _PROXY_COUNTRY_RE.sub(f"-country-{cc}", proxy_url)


def apply_session_to_proxy(proxy_url: str, session_id: str) -> str:
    if not proxy_url or not session_id:
        return proxy_url
    if _PROXY_SESSION_RE.search(proxy_url):
        return _PROXY_SESSION_RE.sub(f"-session-{session_id}", proxy_url)
    if not _PROXY_ROTATING_RE.search(proxy_url):
        return proxy_url
    return _PROXY_USERPASS_RE.sub(rf"\1\2-session-{session_id}\3", proxy_url)


def looks_like_rotating_proxy(proxy_url: str) -> bool:
    return bool(proxy_url) and bool(_PROXY_ROTATING_RE.search(proxy_url))


def random_session_id(n: int = 8) -> str:
    if n <= 0:
        n = 8
    return "".join(secrets.choice(_SESSION_ALPHABET) for _ in range(n))
