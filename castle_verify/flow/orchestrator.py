# castle_verify/flow/orchestrator.py
from __future__ import annotations
import random
import time
from dataclasses import dataclass
from urllib.parse import urlencode
import structlog

from castle_verify.castletoken.generator import Generator, RateLimitedError
from castle_verify.config import endpoints
from castle_verify.config import headers as hdrs
from castle_verify.flow.networkerr import is_edge_block, is_network_error
from castle_verify.httpclient.client import extract_guest_token
from castle_verify.jetfuel.decoder import parse_response
from castle_verify.transaction.parsers import get_ondemand_file_url
from castle_verify.transaction.transaction import ClientTransaction


@dataclass
class Options:
    castle_api_key: str = ""
    enable_client_transaction: bool = False
    disable_utils: bool = False
    castle_token_override: str = ""
    cuid_override: str = ""
    country: str = "US"
    timezone: str = ""
    logger: object = None


def _truncate(s: str, n: int) -> str:
    return s if len(s) <= n else s[:n] + "..."


class Orchestrator:
    def __init__(self, http_client, opts: Options):
        self.http = http_client
        self.castle_api_key = opts.castle_api_key
        self.logger = opts.logger or structlog.get_logger()
        self.enable_client_transaction = opts.enable_client_transaction and not opts.disable_utils
        self.disable_utils = opts.disable_utils
        self.castle_token_override = opts.castle_token_override
        self.cuid_override = opts.cuid_override
        self.country = opts.country
        self.timezone = opts.timezone or hdrs.country_to_timezone(opts.country)

        self.castle = Generator(
            cookie_jar=http_client.session.cookies,
            api_key=opts.castle_api_key,
            country=opts.country,
            browser_info=http_client.browser_info,
            proxy_url=getattr(http_client, "proxy_url", "") or "",
        )

        self.guest_id = ""
        self.guest_token = ""
        self.session_token = ""
        self.next_action = ""
        self._client_transaction: ClientTransaction | None = None
        self._infra_error = False
        self._rate_limited = False

    def rate_limited(self) -> bool:
        return self._rate_limited

    def _record_err(self, exc: Exception) -> bool:
        if isinstance(exc, RateLimitedError):
            self._rate_limited = True
        if is_network_error(exc):
            self._infra_error = True
        return False

    def _cookie_value(self, name: str) -> str:
        return self.http.session.cookies.get(name) or ""

    def step1_fetch_login_page(self) -> bool:
        self.logger.info("Step 1: Fetching login page...")
        headers = hdrs.navigation_headers(self.http.browser_info, "none", "", True)
        try:
            resp, body = self.http.get(endpoints.LOGIN_PAGE, headers)
        except Exception as exc:
            self.logger.error("Step 1 failed (login page)", error=str(exc))
            return self._record_err(exc)

        if resp.status_code >= 400:
            if is_edge_block(resp.status_code, body):
                self.logger.error("Step 1 edge block (CDN/proxy)", status=resp.status_code)
                self._infra_error = True
                return False
            self.logger.error("Step 1 login page bad status", status=resp.status_code)
            return False

        self.guest_id = self._cookie_value("guest_id")
        if not self.guest_id:
            self._infra_error = True
            self.logger.error("Failed to extract guest_id from cookies (infra)")
            return False
        self.guest_token = extract_guest_token(body.decode("utf-8", errors="ignore"))
        if not self.guest_token:
            self._infra_error = True
            self.logger.error("Failed to extract guest_token from HTML (infra)")
            return False
        self.logger.info("OK Guest ID", guest_id=self.guest_id)
        self.logger.info("OK Guest Token", guest_token=_truncate(self.guest_token, 20))

        if not self.enable_client_transaction:
            return True

        self.logger.info("Fetching x.com home page for transaction-id")
        home_headers = hdrs.navigation_headers(
            self.http.browser_info, "same-origin", "https://x.com/i/flow/login", False
        )
        try:
            _, home_body = self.http.get(endpoints.HOME_URL, home_headers)
        except Exception as exc:
            self.logger.error("home page fetch failed", error=str(exc))
            return self._record_err(exc)

        try:
            od_url = get_ondemand_file_url(home_body.decode("utf-8", errors="ignore"))
        except Exception as exc:
            self.logger.error("get ondemand url", error=str(exc))
            return False

        self.logger.info("Fetching ondemand.s file", url=od_url)
        script_headers = hdrs.script_headers(self.http.browser_info, "cross-site", "")
        try:
            _, od_body = self.http.get(od_url, script_headers)
        except Exception as exc:
            self.logger.error("ondemand fetch failed", error=str(exc))
            return self._record_err(exc)

        try:
            self._client_transaction = ClientTransaction.new(
                home_body, od_body.decode("utf-8", errors="ignore")
            )
        except Exception as exc:
            self.logger.error("init ClientTransaction", error=str(exc))
            return False
        self.logger.info("OK ClientTransaction initialized")
        return True

    def step1_5_fetch_castle_token(self) -> bool:
        self.logger.info("Step 1.5: Fetching Castle token...")
        if self.castle_token_override:
            self.castle.set_override(self.castle_token_override, self.cuid_override)
            self.logger.info("OK Pre-generated castle token", token=_truncate(self.castle_token_override, 50))
            if self.cuid_override:
                self.logger.info("OK Pre-generated CUID", cuid=self.cuid_override)
            return True
        try:
            tok = self.castle.generate_token(True, self.country)
        except Exception as exc:
            self.logger.error("Castle generate failed", error=str(exc))
            return self._record_err(exc)
        self.logger.info("OK Castle token", token=_truncate(tok, 50), cuid=self.castle.cuid())
        if self.castle.timezone:
            self.timezone = self.castle.timezone
            self.logger.info("OK Castle timezone", timezone=self.timezone)
        return True

    def step2_warmup_onboarding(self) -> bool:
        self.logger.info("Step 2: Warming onboarding state (landing + login)...")
        if not self.guest_token:
            self.logger.error("Guest token not available")
            return False

        landing_headers = hdrs.jfapi_headers(
            self.http.browser_info, "GET", self.guest_token,
            self._transaction_id("GET", "/onboarding/web/landing"),
            self.timezone, "https://x.com/",
        )
        try:
            resp, body = self.http.get(endpoints.ONBOARDING_LANDING, landing_headers)
        except Exception as exc:
            self.logger.error("Step 2 landing GET", error=str(exc))
            return self._record_err(exc)
        if resp.status_code >= 400:
            if is_edge_block(resp.status_code, body):
                self.logger.error("Step 2 landing edge block", status=resp.status_code)
                self._infra_error = True
                return False
            self.logger.error("Step 2 landing bad status", status=resp.status_code)
            return False
        self.logger.info("OK landing state", bytes=len(body))

        passkey_headers = hdrs.jfapi_headers(
            self.http.browser_info, "GET", self.guest_token,
            self._transaction_id("GET", "/onboarding/web/remotes/passkey_one_fa"),
            self.timezone, "https://x.com/",
        )
        try:
            resp, body = self.http.get(endpoints.ONBOARDING_PASSKEY_ONE_FA, passkey_headers)
        except Exception as exc:
            self.logger.error("Step 2 passkey_one_fa GET", error=str(exc))
            return self._record_err(exc)
        if resp.status_code >= 400:
            if is_edge_block(resp.status_code, body):
                self.logger.error("Step 2 passkey_one_fa edge block", status=resp.status_code)
                self._infra_error = True
                return False
            self.logger.error("Step 2 passkey_one_fa bad status", status=resp.status_code)
            return False
        self.logger.info("OK passkey_one_fa state", bytes=len(body))
        return True

    def step4_begin_login(self, username: str) -> tuple:
        self.logger.info("Step 4: POST begin_login...", username=username)

        try:
            castle_tok = self.castle.get_token()
        except Exception as exc:
            self.logger.error("Castle token", error=str(exc))
            return self._record_err(exc), 0
        if not castle_tok:
            self.logger.error("Empty castle token")
            return False, 0

        body = urlencode({"username_or_email": username, "$castle_token": castle_tok}).encode("utf-8")

        headers = hdrs.jfapi_headers(
            self.http.browser_info, "POST", self.guest_token,
            self._transaction_id("POST", "/onboarding/web/actions/begin_login"),
            self.timezone, "https://x.com/",
        )

        try:
            resp, resp_body = self.http.post(endpoints.BEGIN_LOGIN_ACTION, headers, body)
        except Exception as exc:
            self.logger.error("Step 4 POST", error=str(exc))
            if is_network_error(exc):
                self._infra_error = True
                return False, -1
            return False, 0

        self.logger.debug("Step 4 response", status=resp.status_code, body_bytes=len(resp_body))

        if resp.status_code == 200:
            try:
                result = parse_response(resp_body)
            except Exception as exc:
                self.logger.error("Step 4 decode body", error=str(exc))
                return False, 0
            if result.session_token:
                self.session_token = result.session_token
                self.next_action = result.next_action
                self.logger.info("Step 4 OK", session_token=result.session_token, next_action=result.next_action)
                return True, 200
            if result.error_message.startswith("user_not_found:"):
                self.logger.warning("Step 4 user not found", error=result.error_message, next_action=result.next_action)
                return False, 200
            if "temporarily limited" in result.error_message:
                self.logger.error("Step 4 CASTLE DETECTED", error=result.error_message)
                return False, 200
            self.logger.warning("Step 4 unknown 200 outcome", error=result.error_message, next_action=result.next_action)
            return False, 200

        if is_edge_block(resp.status_code, resp_body):
            self.logger.error("Step 4 edge block (CDN/proxy)", status=resp.status_code)
            self._infra_error = True
            return False, -1
        self.logger.warning("Step 4 unexpected status", status=resp.status_code)
        return False, resp.status_code

    def execute(self, username: str) -> tuple:
        steps = [
            ("Fetch Login Page", self.step1_fetch_login_page),
            ("Fetch Castle Token", self.step1_5_fetch_castle_token),
            ("Warmup Onboarding", self.step2_warmup_onboarding),
        ]
        for i, (name, fn) in enumerate(steps):
            if i > 0:
                time.sleep((100 + random.randrange(300)) / 1000)
            if not fn():
                self.logger.error("Login flow failed", step=name)
                code = -1 if self._infra_error else 0
                return False, code
        ok, code = self.step4_begin_login(username)
        if not ok:
            return False, code
        self.logger.info("OK Login flow completed")
        return True, code

    def _transaction_id(self, method: str, path: str) -> str:
        if self._client_transaction is None:
            return ""
        try:
            return self._client_transaction.generate(method, path)
        except Exception as exc:
            self.logger.warning("transaction id generate", error=str(exc))
            return ""
