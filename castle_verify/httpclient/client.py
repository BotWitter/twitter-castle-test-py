from __future__ import annotations
from dataclasses import dataclass, field
from curl_cffi import requests as curl_requests

from castle_verify.config.browserinfo import BrowserInfo, generate_browser_info
from castle_verify.config.proxy import ProxyConfig
from castle_verify.profiles.chrome147 import resolve_impersonate_target


@dataclass
class Options:
    proxy: ProxyConfig = field(default_factory=ProxyConfig)
    timeout: float = 30.0
    randomize_per_call: bool = False
    browser_mode: str = "random"
    browser_version: int = 0
    platform: str = ""
    browser: str = ""


class Client:
    def __init__(self, session, browser_info: BrowserInfo, proxy_url: str, randomize_per_call: bool):
        self.session = session
        self.browser_info = browser_info
        self.proxy_url = proxy_url
        self.randomize_per_call = randomize_per_call
        self._request_n = 0

    @classmethod
    def new(cls, opts: Options) -> "Client":
        mode = opts.browser_mode or "random"
        bi = generate_browser_info(mode, opts.platform, opts.browser, opts.browser_version)
        target = resolve_impersonate_target(bi.browser_type, bi.version, bi.platform)

        proxy_url = opts.proxy.url()
        proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None

        session = curl_requests.Session(
            impersonate=target,
            proxies=proxies,
            timeout=opts.timeout or 30.0,
        )
        return cls(session=session, browser_info=bi, proxy_url=proxy_url,
                    randomize_per_call=opts.randomize_per_call)

    def randomize(self, opts: Options) -> None:
        fresh = Client.new(opts)
        self.session = fresh.session
        self.browser_info = fresh.browser_info
        self.proxy_url = fresh.proxy_url
        self._request_n = 0

    def apply_custom_headers(self, headers: dict) -> None:
        self.browser_info.custom_headers.update(headers)

    def get(self, url: str, headers: dict):
        resp = self.session.get(url, headers=headers, allow_redirects=False)
        self._request_n += 1
        return resp, resp.content

    def post(self, url: str, headers: dict, body: bytes):
        resp = self.session.post(url, headers=headers, data=body, allow_redirects=False)
        self._request_n += 1
        return resp, resp.content

    def close(self) -> None:
        self.session.close()


def extract_between(text: str, start: str, end: str) -> str:
    si = text.find(start)
    if si < 0:
        return ""
    si += len(start)
    ei = text.find(end, si)
    if ei < 0:
        return ""
    return text[si:ei].replace(" ", "").replace("\n", "")


def extract_guest_token(html: str) -> str:
    return extract_between(html, "gt=", ";")
