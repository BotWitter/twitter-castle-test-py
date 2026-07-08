# castle_verify/transaction/transaction.py
from __future__ import annotations
import base64
import hashlib
import math
import os
import time
from dataclasses import dataclass, field
from bs4 import BeautifulSoup

from castle_verify.transaction import constants
from castle_verify.transaction.cubic import Cubic
from castle_verify.transaction.floathex import float_to_hex
from castle_verify.transaction.interpolate import interpolate
from castle_verify.transaction.jsmath import is_odd, js_round, base64_strip_pad
from castle_verify.transaction.parsers import (
    extract_2d_array, extract_frames, extract_indices, extract_key,
)
from castle_verify.transaction.rotation import rotation_matrix


def _py_round2(x: float) -> float:
    """Replicates Go's math.RoundToEven(x*100)/100 exactly — do not swap for round(x, 2)."""
    scaled = x * 100
    floor_v = math.floor(scaled)
    diff = scaled - floor_v
    if diff < 0.5:
        rounded = floor_v
    elif diff > 0.5:
        rounded = floor_v + 1
    else:
        rounded = floor_v if floor_v % 2 == 0 else floor_v + 1
    return rounded / 100


def _solve(value: float, min_val: float, max_val: float, rounding: bool) -> float:
    r = value * (max_val - min_val) / 255 + min_val
    return math.floor(r) if rounding else _py_round2(r)


@dataclass
class ClientTransaction:
    random_keyword: str = constants.DEFAULT_KEYWORD
    random_number: int = constants.ADDITIONAL_RANDOM_NUMBER
    row_index: int = 0
    key_bytes_indices: list = field(default_factory=list)
    key: str = ""
    key_bytes: bytes = b""
    animation_key: str = ""

    @staticmethod
    def new(home_html: bytes, ondemand_js: str, random_keyword: str = None,
            random_number: int = None) -> "ClientTransaction":
        soup = BeautifulSoup(home_html, "lxml")

        ct = ClientTransaction()
        if random_keyword is not None:
            ct.random_keyword = random_keyword
        if random_number is not None:
            ct.random_number = random_number

        ct.row_index, ct.key_bytes_indices = extract_indices(ondemand_js)
        ct.key = extract_key(soup)
        ct.key_bytes = base64.b64decode(ct.key)
        ct.animation_key = ct._compute_animation_key(soup)
        return ct

    def _compute_animation_key(self, soup: BeautifulSoup) -> str:
        total_time = 4096

        row_index = self.key_bytes[self.row_index] % 16

        frame_time = 1
        for idx in self.key_bytes_indices:
            frame_time *= self.key_bytes[idx] % 16
        frame_time = int(js_round(frame_time / 10) * 10)

        frames = extract_frames(soup)
        arr = extract_2d_array(frames, self.key_bytes)
        if row_index >= len(arr):
            raise ValueError(f"row_index {row_index} out of range (have {len(arr)} rows)")
        frame_row = arr[row_index]
        target_time = frame_time / total_time
        return self._animate(frame_row, target_time)

    def _animate(self, frames: list, target_time: float) -> str:
        if len(frames) < 7:
            raise ValueError(f"animate: frames too short: {len(frames)}")
        from_color = [float(frames[0]), float(frames[1]), float(frames[2]), 1.0]
        to_color = [float(frames[3]), float(frames[4]), float(frames[5]), 1.0]
        from_rotation = [0.0]
        to_rotation = [_solve(float(frames[6]), 60.0, 360.0, True)]

        rest = frames[7:]
        curves = [_solve(float(v), is_odd(i), 1.0, False) for i, v in enumerate(rest)]
        cubic = Cubic(curves)
        val = cubic.value(target_time)

        color = interpolate(from_color, to_color, val)
        color = [max(0.0, min(255.0, c)) for c in color]
        rotation = interpolate(from_rotation, to_rotation, val)
        matrix = rotation_matrix(rotation[0])

        sb: list[str] = []
        for i in range(len(color) - 1):
            n = _round_half_even_int(color[i])
            sb.append(format(n, "x"))
        for v in matrix:
            rounded = _py_round2(v)
            if rounded < 0:
                rounded = -rounded
            hex_val = float_to_hex(rounded)
            if hex_val.startswith("."):
                sb.append("0" + hex_val.lower())
            elif hex_val == "":
                sb.append("0")
            else:
                sb.append(hex_val)
        sb.extend(["0", "0"])

        joined = "".join(sb)
        return constants.STRIP_DOT_DASH_RE.sub("", joined)

    def generate(self, method: str, path: str) -> str:
        time_now = (int(time.time() * 1000) - constants.TIME_EPOCH_MS) // 1000
        mask = os.urandom(1)[0]
        return self.generate_at(method, path, time_now, mask)

    def generate_at(self, method: str, path: str, time_now: int, random_num: int) -> str:
        if not self.animation_key:
            raise ValueError("ClientTransaction not initialized (animation_key empty)")

        time_now_bytes = bytes([
            time_now & 0xFF, (time_now >> 8) & 0xFF,
            (time_now >> 16) & 0xFF, (time_now >> 24) & 0xFF,
        ])

        hash_input = f"{method}!{path}!{time_now}{self.random_keyword}{self.animation_key}"
        digest = hashlib.sha256(hash_input.encode("utf-8")).digest()

        bytes_arr = bytearray()
        bytes_arr += self.key_bytes
        bytes_arr += time_now_bytes
        bytes_arr += digest[:16]
        bytes_arr.append(self.random_number)

        out = bytearray([random_num])
        out += bytes([b ^ random_num for b in bytes_arr])
        return base64_strip_pad(bytes(out))


def _round_half_even_int(x: float) -> int:
    floor_v = math.floor(x)
    diff = x - floor_v
    if diff < 0.5:
        return int(floor_v)
    if diff > 0.5:
        return int(floor_v) + 1
    return int(floor_v) if int(floor_v) % 2 == 0 else int(floor_v) + 1
