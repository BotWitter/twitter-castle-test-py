_NETWORK_ERROR_KEYWORDS = [
    "timeout", "request canceled", "client.timeout",
    "connection refused", "connection reset", "connection aborted",
    "proxy", "eof", "reset by peer",
    "no route to host", "ssl", "tls handshake",
    "name resolution", "failed to do request",
    "remote end closed", "max retries", "read timed out",
    "context deadline", "context canceled",
    "i/o timeout", "broken pipe",
    "http response to https", "server gave http response",
    "http2: ", "stream error", "goaway",
    "dial tcp", "no such host", "network is unreachable",
    # curl_cffi/libcurl transport errors (e.g. "Failed to perform, curl: (56)
    # Connection closed abruptly") use different wording than the Go/net-http
    # phrasing above, so they need their own coverage. "curl: (" alone catches
    # essentially every libcurl-level transport failure since curl_cffi always
    # formats them this way.
    "curl: (", "failed to perform",
    "connect tunnel failed", "couldn't connect to server",
    "closed abruptly", "could not resolve host", "empty reply from server",
    "resolving timed out", "recv failure", "send failure",
]

_EDGE_BLOCK_BODY_SIGNALS = [
    "cloudflare", "attention required", "sorry, you have been blocked",
    "please enable cookies", "cf-ray", "ray id:",
    "akamai reference",
    "<title>error",
    "the request could not be satisfied",
    "perimeterx", "px-captcha",
    "distil", "imperva incapsula",
]

_EDGE_BLOCK_ALWAYS_INFRA_STATUSES = {502, 503, 504, 521, 522, 523, 524, 525, 526, 527, 530, 568}


def is_network_error(exc) -> bool:
    if exc is None:
        return False
    msg = str(exc).lower()
    return any(k in msg for k in _NETWORK_ERROR_KEYWORDS)


def is_edge_block(status: int, body: bytes) -> bool:
    if status == 0:
        return False
    if status in _EDGE_BLOCK_ALWAYS_INFRA_STATUSES:
        return True
    if status in (403, 429):
        lo = body.decode("utf-8", errors="ignore").lower()
        return any(sig in lo for sig in _EDGE_BLOCK_BODY_SIGNALS)
    return False
