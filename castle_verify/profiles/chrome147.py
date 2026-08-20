# castle_verify/profiles/chrome147.py
"""
curl_cffi has no equivalent to the Go project's hand-crafted Chrome 147
ClientHelloSpec (bogdanfinn/utls v1.7.7-barnius) — see
docs/superpowers/specs/2026-07-08-python-port-design.md, "Explicit scope
trade-off". This module picks the closest available curl_cffi `impersonate`
target for a given browser identity; it does not reconstruct the exact
ClientHello bytes.
"""
import re

_CHROME_RE = re.compile(r"^chrome(\d+)$")
_EDGE_RE = re.compile(r"^edge(\d+)$")
_SAFARI_RE = re.compile(r"^safari(\d+)")

# Known-good as of curl_cffi 0.7-0.9 — used only if runtime introspection of
# curl_cffi's BrowserType enum fails (e.g. an API shape change across versions).
_FALLBACK_CHROME = [(120, "chrome120"), (124, "chrome124"), (131, "chrome131"),
                    (136, "chrome136"), (146, "chrome146")]
_FALLBACK_EDGE = [(99, "edge99"), (101, "edge101")]
_FALLBACK_SAFARI = [(17, "safari17_0"), (18, "safari18_0")]


def _enum_target_names() -> list:
    # curl_cffi >= 0.7 exposes targets as a typing.Literal; older versions kept
    # a BrowserType enum in curl_cffi.const.
    try:
        import typing
        from curl_cffi.requests.impersonate import BrowserTypeLiteral
        return list(typing.get_args(BrowserTypeLiteral))
    except Exception:
        pass
    try:
        from curl_cffi.const import BrowserType
        return [m.value if hasattr(m, "value") else str(m) for m in BrowserType]
    except Exception:
        return []


def _enum_targets(pattern) -> list:
    out = []
    for name in _enum_target_names():
        m = pattern.match(name)
        if m:
            out.append((int(m.group(1)), name))
    return sorted(out)


def _targets_for(browser_type: str) -> list:
    if browser_type == "safari":
        return _enum_targets(_SAFARI_RE) or _FALLBACK_SAFARI
    if browser_type == "edge":
        return _enum_targets(_EDGE_RE) or _FALLBACK_EDGE
    # chrome, brave — Brave shares Chromium's TLS stack, no separate curl-impersonate profile exists.
    return _enum_targets(_CHROME_RE) or _FALLBACK_CHROME


def _nearest(version: int, targets: list) -> str:
    if not targets:
        raise RuntimeError("no curl_cffi impersonate targets available")
    return min(targets, key=lambda t: (abs(t[0] - version), -t[0]))[1]


def resolve_impersonate_target(browser_type: str, version: int, platform: str) -> str:
    return _nearest(version, _targets_for(browser_type))
