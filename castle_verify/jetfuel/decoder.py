# castle_verify/jetfuel/decoder.py
from __future__ import annotations
import struct
from dataclasses import dataclass, field


class DecodeError(Exception):
    pass


MAX_COUNT = 100_000


def check_count(n: int, ctx: str) -> None:
    if n > MAX_COUNT:
        raise DecodeError(f"jetfuel: {ctx} count {n} > {MAX_COUNT} (misaligned?)")


def split_frames(data: bytes) -> list:
    frames = []
    pos = 0
    while pos < len(data):
        if len(data) - pos < 4:
            break
        length = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        if len(data) - pos < length:
            raise DecodeError(f"jetfuel: frame truncated: need {length} have {len(data) - pos}")
        frames.append(data[pos:pos + length])
        pos += length
    return frames


class Reader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def remaining(self) -> int:
        return len(self.data) - self.pos

    def u8(self) -> int:
        if self.pos >= len(self.data):
            raise DecodeError(f"jetfuel: u8 eof at {self.pos}")
        v = self.data[self.pos]
        self.pos += 1
        return v

    def i16(self) -> int:
        if self.pos + 2 > len(self.data):
            raise DecodeError(f"jetfuel: i16 eof at {self.pos}")
        v = struct.unpack_from("<h", self.data, self.pos)[0]
        self.pos += 2
        return v

    def i32(self) -> int:
        if self.pos + 4 > len(self.data):
            raise DecodeError(f"jetfuel: i32 eof at {self.pos}")
        v = struct.unpack_from("<i", self.data, self.pos)[0]
        self.pos += 4
        return v

    def i64(self) -> int:
        if self.pos + 8 > len(self.data):
            raise DecodeError(f"jetfuel: i64 eof at {self.pos}")
        v = struct.unpack_from("<q", self.data, self.pos)[0]
        self.pos += 8
        return v

    def f64(self) -> float:
        if self.pos + 8 > len(self.data):
            raise DecodeError(f"jetfuel: f64 eof at {self.pos}")
        v = struct.unpack_from("<d", self.data, self.pos)[0]
        self.pos += 8
        return v

    def bool_(self) -> bool:
        return self.u8() != 0

    def varint(self) -> int:
        val = 0
        shift = 0
        while True:
            b = self.u8()
            low = b & 0x7F
            val += low << shift
            shift += 7
            if b & 0x80 == 0:
                break
            if shift > 63:
                raise DecodeError(f"jetfuel: varint overflow at {self.pos}")
        return val

    def str_(self) -> str:
        length = self.varint()
        if self.pos + length > len(self.data):
            raise DecodeError(f"jetfuel: str length {length} eof at {self.pos}")
        b = self.data[self.pos:self.pos + length]
        self.pos += length
        return b.decode("utf-8", errors="surrogateescape")


def decode_varint_array(r: Reader) -> list:
    count = r.varint()
    check_count(count, "varintArr")
    return [r.varint() for _ in range(count)]


def decode_string_array(r: Reader) -> list:
    count = r.varint()
    return [r.str_() for _ in range(count)]


def decode_i32_array(r: Reader) -> list:
    count = r.varint()
    return [r.i32() for _ in range(count)]


def decode_f64_array(r: Reader) -> list:
    count = r.varint()
    return [r.f64() for _ in range(count)]


def decode_bool_array(r: Reader) -> list:
    count = r.varint()
    return [r.bool_() for _ in range(count)]


def decode_i32_array_array(r: Reader) -> list:
    count = r.varint()
    check_count(count, "i32ArrArr")
    return [decode_i32_array(r) for _ in range(count)]


def decode_string_map(r: Reader) -> dict:
    count = r.varint()
    check_count(count, "strMap")
    m = {}
    for _ in range(count):
        k = r.str_()
        v = r.str_()
        m[k] = v
    return m


@dataclass
class BRef:
    tag: int
    id: int = None
    key: object = None
    root: int = None


def decode_bref(r: Reader) -> BRef:
    tag = r.u8()
    if tag == 0:
        return BRef(tag=tag, id=r.i64())
    if tag == 4:
        v = r.i64()
        rv = r.varint()
        return BRef(tag=tag, id=v, root=rv)
    if tag == 1:
        k = r.i16()
        rv = r.varint()
        return BRef(tag=tag, key=k, root=rv)
    if tag in (2, 3, 7, 8):
        k = r.str_()
        rv = r.varint()
        return BRef(tag=tag, key=k, root=rv)
    if tag in (5, 6, 9, 10, 11):
        rv = r.varint()
        return BRef(tag=tag, root=rv)
    raise DecodeError(f"jetfuel: unknown bref tag {tag} at offset {r.pos}")


@dataclass
class JRef:
    ref: BRef
    prop_ref: int
    is_default: bool


def decode_ref_struct(r: Reader) -> JRef:
    ref = decode_bref(r)
    pr = r.varint()
    isd = r.bool_()
    return JRef(ref=ref, prop_ref=pr, is_default=isd)


@dataclass
class DollarRef:
    ref: BRef


def decode_dollar_ref(r: Reader) -> DollarRef:
    return DollarRef(ref=decode_bref(r))


@dataclass
class SubDispatch:
    tag: int
    value: object = None


@dataclass
class ActionNode:
    action: str
    ref: int


def decode_m_dispatch(r: Reader, depth: int = 0) -> SubDispatch:
    if depth > 10:
        raise DecodeError("jetfuel: M dispatch recursion depth exceeded")
    tag = r.u8()
    if tag == 0:
        val = decode_y_dispatch(r)
    elif tag == 1:
        ref = r.varint()
        action = decode_m_dispatch(r, depth + 1)
        flag = r.bool_()
        cancel = decode_m_dispatch(r, depth + 1) if flag else None
        val = {"ref": ref, "action": action, "cancel": cancel}
    elif tag == 2:
        cnt = r.varint()
        check_count(cnt, "M2.n(e)")
        val = [decode_m_dispatch(r, depth + 1) for _ in range(cnt)]
    elif tag == 3:
        val = decode_m_case3(r, depth)
    elif tag == 4:
        action = decode_m_dispatch(r, depth + 1)
        intensity = r.i16()
        val = {"action": action, "intensity": intensity}
    elif tag == 5:
        ref = r.varint()
        typ = r.u8()
        val = {"ref": ref, "type": typ}
    elif tag == 6:
        val = decode_k_dispatch(r)
    elif tag == 7:
        typ = r.u8()
        flag = r.bool_()
        id_ = r.i64() if flag else None
        val = {"type": typ, "id": id_}
    elif tag == 8:
        val = r.str_()
    elif tag == 9:
        cnt = r.varint()
        check_count(cnt, "M9.urls")
        urls = [r.str_() for _ in range(cnt)]
        pri = r.u8()
        val = {"urls": urls, "priority": pri}
    elif tag == 10:
        action = r.str_()
        ref = r.varint()
        val = ActionNode(action=action, ref=ref)
    elif tag == 11:
        typ = r.u8()
        ref = r.varint()
        val = {"type": typ, "ref": ref}
    elif tag == 12:
        action = decode_m_dispatch(r, depth + 1)
        delay = r.i16()
        val = {"action": action, "delay_seconds": delay}
    elif tag == 13:
        d = r.str_()
        s = r.str_()
        k = r.str_()
        val = {"data": d, "secret": s, "known_device_token": k}
    elif tag == 14:
        text = r.str_()
        flag = r.bool_()
        dismiss = r.str_() if flag else None
        val = {"text": text, "dismiss_text": dismiss}
    elif tag == 15:
        ref = r.varint()
        to = r.varint()
        val = {"ref": ref, "to": to}
    elif tag == 16:
        ref = r.varint()
        cnt = r.varint()
        check_count(cnt, "M16.fields")
        fields = [r.str_() for _ in range(cnt)]
        val = {"ref": ref, "fields": fields}
    elif tag == 17:
        ref = r.varint()
        using = r.varint()
        val = {"ref": ref, "using": using}
    elif tag == 18:
        ref = r.varint()
        fld = r.str_()
        val = {"ref": ref, "field": fld}
    elif tag == 19:
        ref = r.varint()
        typ = r.u8()
        ar = r.bool_()
        val = {"ref": ref, "type": typ, "allows_rotation": ar}
    elif tag == 20:
        ref = r.varint()
        ov = r.varint()
        mode = r.str_()
        val = {"ref": ref, "overlay": ov, "mode": mode}
    elif tag == 21:
        ref = r.varint()
        dur = r.i16()
        anim = r.bool_()
        val = {"ref": ref, "duration": dur, "animation": anim}
    else:
        raise DecodeError(f"jetfuel: unknown M tag {tag} at offset {r.pos}")
    return SubDispatch(tag=tag, value=val)


def decode_m_case3(r: Reader, depth: int):
    r.varint()  # url — discarded, matches Go's decodeMCase3 which returns (nil, nil)
    r.varint()  # body

    def read_opt_m():
        flag = r.bool_()
        return decode_m_dispatch(r, depth + 1) if flag else None

    read_opt_m()  # complete
    read_opt_m()  # error
    read_opt_m()  # optimistic
    return None


def decode_sub_dispatch(r: Reader) -> SubDispatch:
    return decode_m_dispatch(r, 0)


def decode_y_dispatch(r: Reader) -> SubDispatch:
    tag = r.u8()
    if tag == 0:
        val = decode_bref(r)
    elif tag in (1, 5, 7, 8):
        ref = decode_bref(r)
        v = r.varint()
        val = {"ref": ref, "val": v}
    elif tag == 2:
        ref = decode_bref(r)
        v = r.i16()
        val = {"ref": ref, "val": v}
    elif tag == 3:
        ref = decode_bref(r)
        s = r.str_()
        val = {"ref": ref, "str": s}
    elif tag == 4:
        ref = decode_bref(r)
        v = r.varint()
        flag = r.bool_()
        opt_i16 = r.i16() if flag else None
        val = {"ref": ref, "val": v, "opt_int16": opt_i16}
    elif tag == 6:
        ref = decode_bref(r)
        flag = r.bool_()
        pair = None
        if flag:
            a = r.varint()
            b = r.varint()
            pair = (a, b)
        val = {"ref": ref, "pair": pair}
    else:
        raise DecodeError(f"jetfuel: unknown y tag {tag} at offset {r.pos}")
    return SubDispatch(tag=tag, value=val)


def decode_k_dispatch(r: Reader) -> SubDispatch:
    tag = r.u8()
    if tag in (0, 9):
        r.varint()
        flag = r.bool_()
        if flag:
            r.varint()
        r.bool_()
    elif tag == 1:
        r.varint()
        f1 = r.bool_()
        if f1:
            r.varint()
        f2 = r.bool_()
        if f2:
            r.varint()
        r.bool_()
    elif tag in (2, 3, 4, 5, 6):
        pass
    elif tag == 8:
        r.varint()
    else:
        raise DecodeError(f"jetfuel: unknown k tag {tag} at offset {r.pos}")
    return SubDispatch(tag=tag)


def decode_z_dispatch(r: Reader, depth: int = 0) -> SubDispatch:
    if depth > 10:
        raise DecodeError("jetfuel: z dispatch recursion depth exceeded")
    tag = r.u8()
    if tag in (0, 15):
        val = decode_bref(r)
    elif tag in (1, 2, 5, 6, 7, 8):
        ref = decode_bref(r)
        v = r.varint()
        val = {"ref": ref, "val": v}
    elif tag in (3, 4):
        ref = decode_bref(r)
        arr = decode_varint_array(r)
        val = {"ref": ref, "arr": arr}
    elif tag in (9, 10, 11):
        ref = decode_bref(r)
        s = r.str_()
        val = {"ref": ref, "str": s}
    elif tag in (12, 13):
        a = decode_z_dispatch(r, depth + 1)
        b = decode_z_dispatch(r, depth + 1)
        val = (a, b)
    elif tag == 14:
        val = decode_z_dispatch(r, depth + 1)
    else:
        raise DecodeError(f"jetfuel: unknown z tag {tag} at offset {r.pos}")
    return SubDispatch(tag=tag, value=val)


@dataclass
class SRecord:
    field0: str
    field1: dict
    field2: dict
    field3: str
    field4: int


def decode_s_record(r: Reader) -> SRecord:
    f0 = r.str_()
    f1 = decode_string_map(r)
    f2 = decode_string_map(r)
    f3 = r.str_()
    f4 = r.u8()
    return SRecord(f0, f1, f2, f3, f4)


@dataclass
class TaggedStringEntry:
    tag: int
    text: str
    opt_str: str = None


def decode_tagged_string_array(r: Reader) -> list:
    count = r.varint()
    check_count(count, "taggedStrArr")
    out = []
    for _ in range(count):
        tag = r.u8()
        text = r.str_()
        flag = r.bool_()
        opt_str = r.str_() if flag else None
        out.append(TaggedStringEntry(tag=tag, text=text, opt_str=opt_str))
    return out


@dataclass
class L25Pair:
    matrix: list
    action: SubDispatch


def decode_l25_array(r: Reader) -> list:
    count = r.varint()
    check_count(count, "l25Arr")
    out = []
    for _ in range(count):
        m = decode_i32_array_array(r)
        sd = decode_sub_dispatch(r)
        out.append(L25Pair(matrix=m, action=sd))
    return out


def decode_i16_var_map(r: Reader) -> dict:
    count = r.varint()
    check_count(count, "i16map")
    m = {}
    for _ in range(count):
        k = r.i16()
        v = r.varint()
        m[k] = v
    return m


@dataclass
class Element:
    type: int
    props: dict
    children: list
    id: int = None
    extend: int = None


def decode_element(r: Reader) -> Element:
    typ = r.i16()
    props = decode_i16_var_map(r)
    children = decode_varint_array(r)
    id_ = r.i64() if r.bool_() else None
    extend = r.varint() if r.bool_() else None
    return Element(type=typ, props=props, children=children, id=id_, extend=extend)


def decode_element_array(r: Reader) -> list:
    count = r.varint()
    check_count(count, "els")
    return [decode_element(r) for _ in range(count)]


@dataclass
class Prop:
    tag: int
    value: object = None


def decode_prop(r: Reader) -> Prop:
    tag = r.u8()
    if tag in (0, 11):
        val = r.str_()
    elif tag == 1:
        val = r.i32()
    elif tag == 3:
        val = decode_i32_array_array(r)
    elif tag in (4, 14):
        val = r.i64()
    elif tag == 5:
        val = r.f64()
    elif tag == 6:
        val = r.bool_()
    elif tag in (7, 10, 15):
        val = r.varint()
    elif tag in (8, 21, 24):
        val = decode_varint_array(r)
    elif tag == 12:
        val = decode_tagged_string_array(r)
    elif tag == 13:
        val = None
    elif tag == 16:
        val = decode_i16_var_map(r)
    elif tag == 17:
        val = decode_string_map(r)
    elif tag == 18:
        val = decode_ref_struct(r)
    elif tag == 31:
        val = decode_dollar_ref(r)
    elif tag == 19:
        val = decode_m_dispatch(r, 0)
    elif tag == 22:
        val = decode_z_dispatch(r, 0)
    elif tag == 25:
        val = decode_l25_array(r)
    elif tag == 26:
        val = decode_string_array(r)
    elif tag == 27:
        val = decode_i32_array(r)
    elif tag == 28:
        val = decode_f64_array(r)
    elif tag == 29:
        val = decode_bool_array(r)
    elif tag == 30:
        val = decode_s_record(r)
    else:
        raise DecodeError(f"jetfuel: unknown prop tag {tag} at offset {r.pos}")
    return Prop(tag=tag, value=val)


def decode_prop_array(r: Reader) -> list:
    count = r.varint()
    return [decode_prop(r) for _ in range(count)]


@dataclass
class RootMessage:
    els: list
    props: list
    ts: int
    children: list = field(default_factory=list)
    id: int = None
    extend: int = None


def decode_root(r: Reader) -> RootMessage:
    els = decode_element_array(r)
    props = decode_prop_array(r)
    ts = r.i32()
    return RootMessage(els=els, props=props, ts=ts)


def decode_message(frame: bytes):
    r = Reader(frame)
    tag = r.u8()
    if tag == 0:
        return decode_root(r)
    if tag in (1, 2):
        return None
    raise DecodeError(f"jetfuel: unknown top tag {tag} at offset 0")


@dataclass
class Result:
    error_message: str = ""
    session_token: str = ""
    next_action: str = ""


def parse_response(body: bytes) -> Result:
    frames = split_frames(body)
    res = Result()
    for frame in frames:
        msg = decode_message(frame)
        if msg is None:
            continue
        for prop in msg.props:
            if prop.tag == 17:
                sm = prop.value
                if not isinstance(sm, dict):
                    continue
                if sm.get("errors"):
                    res.error_message = sm["errors"]
                if sm.get("message") and not res.error_message:
                    res.error_message = sm["message"]
                if sm.get("session_token"):
                    res.session_token = sm["session_token"]
            elif prop.tag == 30:
                sr = prop.value
                if not isinstance(sr, SRecord):
                    continue
                if sr.field0 and not res.next_action:
                    res.next_action = sr.field0
                if sr.field1.get("session_token"):
                    res.session_token = sr.field1["session_token"]
                if sr.field1.get("errors"):
                    res.error_message = sr.field1["errors"]
                if sr.field1.get("missing_account"):
                    res.error_message = "user_not_found:" + sr.field1["missing_account"]
                if sr.field2.get("session_token"):
                    res.session_token = sr.field2["session_token"]
    return res
