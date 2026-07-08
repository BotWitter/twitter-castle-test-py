"""castle-verify-mt — multi-thread login harness."""
import argparse
import os
import queue
import signal
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import structlog

from castle_verify.cli.fatal import rate_limit_exit
from castle_verify.config.proxy import ProxyConfig, normalize_proxy, proxy_from_env
from castle_verify.config.proxycountry import (
    apply_country_to_proxy, apply_session_to_proxy, looks_like_rotating_proxy, random_session_id,
)
from castle_verify.flow.orchestrator import Options as FlowOptions, Orchestrator
from castle_verify.httpclient.client import Client, Options as HttpOptions


def parse_mt_args():
    parser = argparse.ArgumentParser(prog="castle_verify_mt")
    parser.add_argument("--threads", type=int, default=5, help="Worker count")
    parser.add_argument("--count", type=int, default=20, help="Total accounts to process")
    parser.add_argument("--username", default="eloncr", help="Username to use")
    parser.add_argument("--proxy", default="",
                         help="Proxy (http://user:pass@host:port, host:port:user:pass, or host:port). "
                              "Falls back to HTTP(S)_PROXY env.")
    parser.add_argument("--debug", action="store_true", help="Debug logging")
    parser.add_argument("--version", type=int, default=149, help="Browser version")
    parser.add_argument("--no-transaction", action="store_true", help="Disable X-Client-Transaction-Id")
    parser.add_argument("--disableutils", action="store_true", help="Drop x-client-transaction-id")
    parser.add_argument("--country", default="us", help="ISO 3166-1 alpha-2 country (proxy + Castle payload)")
    parser.add_argument("--browser-mode", default="static", help="static or random")
    parser.add_argument("--browser", default="chrome", help="Browser type")
    parser.add_argument("--platform", default="Windows", help="Platform")
    parser.add_argument("--api-key", default="", help="Castle API key (falls back to CASTLE_API_KEY env)")
    args = parser.parse_args()

    if not args.api_key:
        args.api_key = os.environ.get("CASTLE_API_KEY", "")

    raw = args.proxy or proxy_from_env().url()
    try:
        normalized = normalize_proxy(raw)
    except ValueError as exc:
        print(f"invalid --proxy: {exc}", file=sys.stderr)
        sys.exit(2)
    if args.threads > 1 and not normalized:
        print("--proxy (or HTTP(S)_PROXY env) is required when --threads > 1 "
              "(concurrent workers must not share a single direct connection/IP)", file=sys.stderr)
        sys.exit(2)
    args.proxy = apply_country_to_proxy(normalized, args.country)

    args.session_rotation = False
    if looks_like_rotating_proxy(args.proxy):
        answer = input(
            "Proxy looks like a rotating-type proxy. Append a fresh -session-XXX tag to the "
            "username on each worker attempt? Only say yes if your provider's username format "
            "supports it — an unsupported tag gets the CONNECT rejected with 403. Add auto session? [y/N]: "
        ).strip().lower()
        args.session_rotation = answer in ("y", "yes")

    return args


class Stats:
    def __init__(self):
        self._lock = threading.Lock()
        self.total = 0
        self.success = 0
        self.failed = 0
        self.infra = 0

    def add_total(self):
        with self._lock:
            self.total += 1

    def add_success(self):
        with self._lock:
            self.success += 1

    def add_failed(self):
        with self._lock:
            self.failed += 1

    def add_infra(self):
        with self._lock:
            self.infra += 1

    def snapshot(self):
        with self._lock:
            return self.total, self.success, self.failed, self.infra


def pct(n: int, total: int) -> float:
    if total == 0:
        return 0.0
    return n * 100 / total


def run_one(args, proxy_config: ProxyConfig, log, acct_id: int):
    try:
        http_client = Client.new(HttpOptions(
            proxy=proxy_config, timeout=30.0, browser_mode=args.browser_mode,
            browser=args.browser, platform=args.platform, browser_version=args.version,
        ))
    except Exception as exc:
        log.error("HTTP client init", error=str(exc))
        return False, 0, True

    try:
        enable_tx = not args.no_transaction and not args.disableutils
        orch = Orchestrator(http_client, FlowOptions(
            castle_api_key=args.api_key, enable_client_transaction=enable_tx,
            disable_utils=args.disableutils, country=args.country,
            logger=log.bind(acct=acct_id),
        ))
        success, code = orch.execute(args.username)
        if orch.rate_limited():
            rate_limit_exit(bool(args.api_key))
        return success, code, code == -1
    finally:
        http_client.close()


def worker(worker_id, jobs, stats, args, log, stop_event):
    worker_log = log.bind(w=worker_id)
    while True:
        try:
            job_id = jobs.get_nowait()
        except queue.Empty:
            return
        if stop_event.is_set():
            return
        stats.add_total()

        ok, code, infra = False, 0, False
        max_attempts = 2
        for attempt in range(1, max_attempts + 1):
            if stop_event.is_set():
                return
            proxy_url = args.proxy
            if args.session_rotation:
                proxy_url = apply_session_to_proxy(proxy_url, random_session_id(8))
            pc = ProxyConfig(http=proxy_url, https=proxy_url)
            ok, code, infra = run_one(args, pc, worker_log, job_id)
            if ok or not (infra or code == -1):
                break
            if attempt < max_attempts:
                worker_log.warning("Infra error — retrying with new session/proxy",
                                    acct=job_id, attempt=attempt, code=code)

        if ok:
            stats.add_success()
        elif infra or code == -1:
            stats.add_infra()
        else:
            stats.add_failed()


def progress_reporter(stats, start_time, log, stop_event):
    while not stop_event.wait(5.0):
        total, success, failed, infra = stats.snapshot()
        effective = total - infra
        elapsed = time.time() - start_time
        log.info("Progress", total=total, success=success, failed=failed, infra=infra,
                  success_rate=pct(success, effective), rps=(total / elapsed if elapsed > 0 else 0.0))


def main():
    args = parse_mt_args()
    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(10 if args.debug else 20),
        processors=[structlog.processors.TimeStamper(fmt="%H:%M:%S"), structlog.dev.ConsoleRenderer()],
    )
    log = structlog.get_logger()

    stop_event = threading.Event()

    def handle_signal(signum, frame):
        if stop_event.is_set():
            print("second interrupt — forcing exit", file=sys.stderr)
            os._exit(130)
        print("interrupt — shutting down workers...", file=sys.stderr)
        stop_event.set()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    jobs = queue.Queue()
    for i in range(args.count):
        jobs.put(i)

    stats = Stats()
    log.info("Starting multi-thread harness", threads=args.threads, count=args.count,
              username=args.username, disableutils=args.disableutils)

    start = time.time()
    threads = [
        threading.Thread(target=worker, args=(i, jobs, stats, args, log, stop_event), daemon=True)
        for i in range(args.threads)
    ]
    reporter = threading.Thread(target=progress_reporter, args=(stats, start, log, stop_event), daemon=True)

    for t in threads:
        t.start()
    reporter.start()
    for t in threads:
        t.join()
    stop_event.set()

    total, success, failed, infra = stats.snapshot()
    duration = time.time() - start
    effective = total - infra
    print("\n=== Final Stats ===")
    print(f"Duration:    {duration:.3f}s")
    print(f"Total:       {total}")
    print(f"Effective:   {effective} (total - infra)")
    print(f"Success:     {success} ({pct(success, effective):.1f}% of effective, {pct(success, total):.1f}% of total)")
    print(f"Failed:      {failed}")
    print(f"Infra err:   {infra} (timeout / proxy / TLS / DNS)")
    print(f"Throughput:  {(total / duration if duration > 0 else 0.0):.2f} req/s")


if __name__ == "__main__":
    main()
