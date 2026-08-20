from __future__ import annotations
from castle_verify.config.browserinfo import BrowserInfo

_WEB_BEARER_TOKEN = (
    "AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA"
)

_IOS_NAVIGATION_ORDER = [
    "sec-fetch-dest", "user-agent", "upgrade-insecure-requests", "accept",
    "sec-fetch-site", "sec-fetch-mode", "accept-language", "priority",
    "accept-encoding", "referer",
]
_IOS_SCRIPT_ORDER = [
    "sec-fetch-dest", "accept-language", "accept-encoding", "sec-fetch-mode",
    "user-agent", "accept", "referer", "sec-fetch-site", "priority",
]
_JFAPI_ORDER = [
    "x-jf-client-theme", "authorization", "sec-ch-ua-platform", "accept-language",
    "timezone", "sec-ch-ua", "sec-ch-ua-mobile", "x-twitter-active-user",
    "x-twitter-client-language", "x-guest-token", "user-agent", "x-jf-v",
    "content-type", "accept", "accept-encoding", "cache-control", "pragma",
    "priority", "origin", "referer", "sec-fetch-dest", "sec-fetch-mode", "sec-fetch-site",
]
_IOS_API_ORDER = [
    "sec-fetch-dest", "accept-language", "accept-encoding", "sec-fetch-mode",
    "x-twitter-active-user", "x-twitter-client-language", "x-csrf-token",
    "x-guest-token", "x-client-transaction-id", "user-agent", "authorization",
    "accept", "content-type", "referer", "sec-fetch-site",
]

_COUNTRY_TIMEZONES = {
    "TR": "Europe/Istanbul", "US": "America/New_York", "GB": "Europe/London",
    "UK": "Europe/London", "DE": "Europe/Berlin", "FR": "Europe/Paris",
    "ES": "Europe/Madrid", "IT": "Europe/Rome", "NL": "Europe/Amsterdam",
    "JP": "Asia/Tokyo", "BR": "America/Sao_Paulo", "IN": "Asia/Kolkata",
    "AU": "Australia/Sydney", "CA": "America/Toronto", "MX": "America/Mexico_City",
    "RU": "Europe/Moscow",
}


def country_to_timezone(country: str) -> str:
    return _COUNTRY_TIMEZONES.get(country.upper(), "Etc/UTC")


def _apply_chromium_ch_hints(h: dict, bi: BrowserInfo) -> None:
    ua = bi.sec_ch_ua()
    if ua:
        h["sec-ch-ua"] = ua
        h["sec-ch-ua-mobile"] = bi.sec_ch_ua_mobile()
        h["sec-ch-ua-platform"] = bi.sec_ch_ua_platform()


def _reorder(h: dict, order: list[str]) -> dict:
    out = {}
    for k in order:
        if k in h:
            out[k] = h[k]
    for k, v in h.items():
        if k not in out:
            out[k] = v
    return out


def navigation_headers(bi: BrowserInfo, site: str, referer: str, is_first_request: bool) -> dict:
    h: dict[str, str] = {}
    if bi.is_ios():
        h["accept"] = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
        h["accept-language"] = bi.accept_language()
        h["accept-encoding"] = "gzip, deflate, br, zstd"
        h["priority"] = "u=0, i"
        h["sec-fetch-dest"] = "document"
        h["sec-fetch-mode"] = "navigate"
        h["sec-fetch-site"] = site
        h["upgrade-insecure-requests"] = "1"
        h["user-agent"] = bi.user_agent()
        if referer:
            h["referer"] = referer
        return _reorder(h, _IOS_NAVIGATION_ORDER)

    h["accept"] = ("text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,"
                   "image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7")
    h["accept-language"] = bi.accept_language()
    h["accept-encoding"] = "gzip, deflate, br, zstd"
    h["cache-control"] = "no-cache" if is_first_request else "max-age=0"
    h["pragma"] = "no-cache"
    h["priority"] = "u=0, i"
    h["sec-fetch-dest"] = "document"
    h["sec-fetch-mode"] = "navigate"
    h["sec-fetch-site"] = site
    h["sec-fetch-user"] = "?1"
    h["upgrade-insecure-requests"] = "1"
    h["user-agent"] = bi.user_agent()
    if referer:
        h["referer"] = referer
    if bi.browser_type == "brave":
        h["dnt"] = "1"
        h["sec-gpc"] = "1"
    _apply_chromium_ch_hints(h, bi)
    return h


def script_headers(bi: BrowserInfo, site: str = "", referer: str = "") -> dict:
    site = site or "cross-site"
    referer = referer or "https://x.com/"
    h: dict[str, str] = {}
    h["accept"] = "*/*"
    h["accept-language"] = bi.accept_language()
    h["accept-encoding"] = "gzip, deflate, br, zstd"
    h["priority"] = "u=2"
    h["referer"] = referer
    h["sec-fetch-dest"] = "script"
    h["sec-fetch-mode"] = "no-cors"
    h["sec-fetch-site"] = site
    h["user-agent"] = bi.user_agent()
    if bi.is_ios():
        return _reorder(h, _IOS_SCRIPT_ORDER)
    if bi.browser_type == "brave":
        h["dnt"] = "1"
        h["sec-gpc"] = "1"
    _apply_chromium_ch_hints(h, bi)
    return h


def jfapi_headers(bi: BrowserInfo, method: str, guest_token: str, transaction_id: str,
                   timezone: str, referer: str) -> dict:
    referer = referer or "https://x.com/"
    timezone = timezone or "Etc/UTC"
    h: dict[str, str] = {}
    h["accept"] = "*/*"
    h["accept-language"] = "en"
    h["accept-encoding"] = "gzip, deflate, br, zstd"
    h["authorization"] = f"Bearer {_WEB_BEARER_TOKEN}"
    h["cache-control"] = "no-cache"
    if method.upper() == "POST":
        h["content-type"] = "application/x-www-form-urlencoded"
    h["origin"] = "https://x.com"
    h["pragma"] = "no-cache"
    h["priority"] = "u=1, i"
    h["referer"] = referer
    h["sec-fetch-dest"] = "empty"
    h["sec-fetch-mode"] = "cors"
    h["sec-fetch-site"] = "same-site"
    h["timezone"] = timezone
    h["user-agent"] = bi.user_agent()
    h["x-guest-token"] = guest_token
    h["x-jf-client-theme"] = "dark"
    h["x-jf-v"] = "JP-5"
    h["x-twitter-active-user"] = "yes"
    h["x-twitter-client-language"] = "en"
    if bi.browser_type == "brave":
        h["dnt"] = "1"
        h["sec-gpc"] = "1"
    _apply_chromium_ch_hints(h, bi)
    h.update(bi.custom_headers)
    return _reorder(h, _JFAPI_ORDER)


def api_headers(bi: BrowserInfo, guest_token: str, transaction_id: str) -> dict:
    h: dict[str, str] = {}
    h["accept"] = "*/*"
    h["accept-language"] = bi.accept_language()
    h["accept-encoding"] = "gzip, deflate, br, zstd"
    h["authorization"] = f"Bearer {_WEB_BEARER_TOKEN}"
    h["content-type"] = "application/json"
    h["referer"] = "https://x.com/"
    h["sec-fetch-dest"] = "empty"
    h["sec-fetch-mode"] = "cors"
    h["sec-fetch-site"] = "same-site"
    h["user-agent"] = bi.user_agent()
    h["x-guest-token"] = guest_token
    h["x-twitter-active-user"] = "yes"
    h["x-twitter-client-language"] = "en"
    if transaction_id:
        h["x-client-transaction-id"] = transaction_id
    if bi.is_ios():
        h.update(bi.custom_headers)
        return _reorder(h, _IOS_API_ORDER)
    if bi.browser_type == "brave":
        h["dnt"] = "1"
        h["sec-gpc"] = "1"
    _apply_chromium_ch_hints(h, bi)
    h.update(bi.custom_headers)
    return h
