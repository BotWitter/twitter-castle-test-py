import base64
import math


def js_round(num: float) -> float:
    x = math.floor(num)
    if (num - x) >= 0.5:
        x = math.ceil(num)
    return math.copysign(x, num)


def is_odd(n: int) -> float:
    return -1.0 if n % 2 != 0 else 0.0


def base64_encode(b: bytes) -> str:
    return base64.b64encode(b).decode("ascii")


def base64_strip_pad(b: bytes) -> str:
    return base64.b64encode(b).decode("ascii").rstrip("=")
