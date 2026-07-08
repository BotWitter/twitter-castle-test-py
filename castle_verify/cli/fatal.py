import os
import sys
import threading

_rate_limit_lock = threading.Lock()
_rate_limit_fired = False


def rate_limit_exit(has_api_key: bool) -> None:
    global _rate_limit_fired
    with _rate_limit_lock:
        already_fired = _rate_limit_fired
        _rate_limit_fired = True

    if already_fired:
        threading.Event().wait()
        return

    print(file=sys.stderr)
    print("  Castle API rate limit reached (HTTP 429).", file=sys.stderr)
    if has_api_key:
        print("  Your request rate is too high — reduce --threads (or slow down) and try again.", file=sys.stderr)
    else:
        print("  No API key set: the free tier is rate limited. Purchase a Castle API key and", file=sys.stderr)
        print("  pass it via --api-key or the CASTLE_API_KEY environment variable.", file=sys.stderr)
    print("\n  Press Enter to exit...", end="", file=sys.stderr)
    try:
        input()
    except EOFError:
        pass
    os._exit(1)
