from __future__ import annotations
import time
import uuid
from dataclasses import dataclass, field
import requests

from castle_verify.config import endpoints
from castle_verify.config.browserinfo import BrowserInfo

_CACHE_DURATION_SECONDS = 60


class RateLimitedError(Exception):
    """Castle backend returned HTTP 429."""


def _generate_cuid() -> str:
    return str(uuid.uuid4())


@dataclass
class Generator:
    cookie_jar: object
    api_key: str
    country: str
    browser_info: BrowserInfo
    proxy_url: str = ""
    cached_token: str = ""
    cached_cuid: str = ""
    token_timestamp: float = 0.0
    timezone: str = ""
    _http: requests.Session = field(default_factory=requests.Session)

    def __post_init__(self):
        self.country = (self.country or "US").upper()

    def has_api_key(self) -> bool:
        return bool(self.api_key)

    def _fetch_public_ip(self) -> str:
        proxies = None
        if self.proxy_url:
            proxies = {"http": self.proxy_url, "https": self.proxy_url}
        for url in (endpoints.IP_ECHO_URL, endpoints.IP_ECHO_FALLBACK_URL):
            try:
                resp = self._http.get(url, proxies=proxies, timeout=10.0)
                if resp.status_code == 200:
                    ip = resp.text.strip()
                    if ip:
                        return ip
            except Exception:
                continue
        return ""

    def cuid(self) -> str:
        return self.cached_cuid

    def _apply_cuid_cookie(self, cuid: str) -> None:
        if self.cookie_jar is None:
            return
        for host in ("x.com", "twitter.com"):
            self.cookie_jar.set("__cuid", cuid, domain="." + host, path="/")

    def set_override(self, token: str, cuid: str) -> None:
        self.cached_token = token
        self.cached_cuid = cuid
        self.token_timestamp = time.time()
        self._apply_cuid_cookie(cuid)

    def generate_token(self, force: bool, country: str = "") -> str:
        if not force and self.cached_token:
            return self.cached_token
        self.cached_cuid = _generate_cuid()
        cuid = self.cached_cuid
        self._apply_cuid_cookie(cuid)

        cc = (country or self.country).upper()
        payload = {
            "userAgent": self.browser_info.user_agent(),
            "cuid": cuid,
            "country": cc,
            "sec-ch-ua": self.browser_info.sec_ch_ua(),
        }
        ip = self._fetch_public_ip()
        if ip:
            payload["ip"] = ip
        headers = {"Content-Type": "application/json", "User-Agent": self.browser_info.user_agent()}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        resp = self._http.post(
            endpoints.CASTLE_BASE_URL + endpoints.CASTLE_TOKEN_PATH,
            json=payload, headers=headers, timeout=15.0,
        )
        if resp.status_code == 429:
            raise RateLimitedError("castle: rate limited (HTTP 429)")

        data = resp.json()
        token = data.get("token", "")
        if not token:
            raise RuntimeError(f"castle returned empty token (status {resp.status_code})")

        resp_headers = data.get("headers") or {}
        tz = resp_headers.get("timezone", "")
        if tz:
            self.timezone = tz

        effective_cuid = data.get("cuid") or cuid
        self.cached_token = token
        self.cached_cuid = effective_cuid
        self.token_timestamp = time.time()
        self._apply_cuid_cookie(effective_cuid)
        return token

    def get_token(self) -> str:
        if self.cached_token and (time.time() - self.token_timestamp) <= _CACHE_DURATION_SECONDS:
            return self.cached_token
        return self.generate_token(True)
