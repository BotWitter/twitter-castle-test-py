"""castle-verify — single-account X.com login CLI."""
import argparse
import os
import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import structlog

from castle_verify.cli.fatal import rate_limit_exit
from castle_verify.config import endpoints
from castle_verify.config.proxy import ProxyConfig, parse_proxy, proxy_from_env
from castle_verify.flow.orchestrator import Options as FlowOptions, Orchestrator
from castle_verify.httpclient.client import Client, Options as HttpOptions


def parse_args():
    parser = argparse.ArgumentParser(prog="castle_verify")
    parser.add_argument("--proxy", default="",
                         help="Proxy (http://user:pass@host:port, host:port:user:pass, or host:port). "
                              "Falls back to HTTP(S)_PROXY env when empty.")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    parser.add_argument("--api-key", default="", help="Optional Castle API key")
    parser.add_argument("--version", type=int, default=149, help="Browser version")
    parser.add_argument("--no-transaction", action="store_true", help="Disable X-Client-Transaction-Id")
    parser.add_argument("--disableutils", action="store_true", help="Drop x-client-transaction-id")
    parser.add_argument("--user-agent", default="", help="Override navigator.userAgent (sec-ch-ua derived from this)")
    parser.add_argument("--country", default="us",
                         help="ISO 3166-1 alpha-2 country (rewrites proxy -country-XX + Castle payload)")
    parser.add_argument("--browser-mode", default="static", help="static (default chrome 147 Windows) or random")
    parser.add_argument("--browser", default="chrome", help="Browser type (chrome/brave/edge/safari)")
    parser.add_argument("--platform", default="Windows", help="Platform (Windows/macOS/iOS/Android)")
    parser.add_argument("username", nargs="?", default="eloncr")
    return parser.parse_args()


def setup_logger(debug: bool):
    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(10 if debug else 20),
        processors=[structlog.processors.TimeStamper(fmt="%H:%M:%S"), structlog.dev.ConsoleRenderer()],
    )
    return structlog.get_logger()


def resolve_proxy(raw: str, log) -> ProxyConfig:
    if not raw:
        raw = proxy_from_env().url()
    if not raw:
        log.warning("No proxy set (pass --proxy or set HTTP(S)_PROXY) — connecting directly")
        return ProxyConfig()
    try:
        pc = parse_proxy(raw)
    except ValueError as exc:
        log.error("Invalid proxy — connecting directly", error=str(exc))
        return ProxyConfig()
    log.info("Using proxy", proxy=pc.url())
    return pc


def run() -> int:
    args = parse_args()
    log = setup_logger(args.debug)

    pc = resolve_proxy(args.proxy, log)
    enable_tx = not args.no_transaction and not args.disableutils

    log.info("Starting login flow", country=args.country.upper())
    log.info("Settings", transaction_id=enable_tx, disableutils=args.disableutils)

    http_client = Client.new(HttpOptions(
        proxy=pc, timeout=30.0, browser_mode=args.browser_mode,
        browser=args.browser, platform=args.platform, browser_version=args.version,
    ))

    bi = http_client.browser_info
    if args.user_agent:
        if bi.apply_user_agent(args.user_agent):
            log.info("Browser identity overridden", ua=args.user_agent)
        else:
            log.warning("UA did not match known pattern — keeping default identity", ua=args.user_agent)

    log.info("Browser identity", platform=bi.platform, browser=bi.browser_type,
              version=bi.version, user_agent=bi.user_agent())

    api_key = args.api_key or os.environ.get("CASTLE_API_KEY", "")
    log.info("Castle backend", castle_base_url=endpoints.CASTLE_BASE_URL)

    orch = Orchestrator(http_client, FlowOptions(
        castle_api_key=api_key, enable_client_transaction=enable_tx,
        disable_utils=args.disableutils, country=args.country, logger=log,
    ))

    try:
        ok, code = orch.execute(args.username)
        if orch.rate_limited():
            rate_limit_exit(bool(api_key))
        if ok:
            log.info("Authentication completed successfully")
            return 0
        log.error("Authentication failed", status=code)
        return 1
    finally:
        http_client.close()


def _install_signal_handler():
    def handler(signum, frame):
        print("interrupt — exiting", file=sys.stderr)
        os._exit(130)
    signal.signal(signal.SIGINT, handler)
    signal.signal(signal.SIGTERM, handler)


def main():
    _install_signal_handler()
    sys.exit(run())


if __name__ == "__main__":
    main()
