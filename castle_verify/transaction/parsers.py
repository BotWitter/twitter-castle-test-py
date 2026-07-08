# castle_verify/transaction/parsers.py
import re
from bs4 import BeautifulSoup, Tag
from castle_verify.transaction import constants


def extract_indices(ondemand_js: str) -> tuple:
    matches = constants.INDICES_RE.findall(ondemand_js)
    if not matches:
        raise ValueError("Couldn't get KEY_BYTE indices")
    all_ints = [int(m[1]) for m in matches]
    return all_ints[0], all_ints[1:]


def extract_key(soup: BeautifulSoup) -> str:
    tag = soup.find("meta", attrs={"name": "twitter-site-verification"})
    if tag is None:
        raise ValueError("Couldn't get [twitter-site-verification] key from the page source")
    content = tag.get("content")
    if content is None:
        raise ValueError("twitter-site-verification meta has no content attr")
    return content


def extract_frames(soup: BeautifulSoup) -> list:
    return soup.select('[id^="loading-x-anim"]')


def extract_2d_array(frames: list, key_bytes: bytes) -> list:
    if len(key_bytes) < 6:
        raise ValueError("key_bytes too short for index 5")
    idx = key_bytes[5] % 4
    if idx >= len(frames):
        raise ValueError(f"frame index {idx} out of range (have {len(frames)})")
    frame = frames[idx]

    children = [c for c in frame.find_all(recursive=False)]
    if not children:
        raise ValueError("no children in frame")
    first = children[0]
    inner_children = [c for c in first.find_all(recursive=False)]
    if len(inner_children) < 2:
        raise ValueError("no children[1] in inner element")
    second = inner_children[1]

    d_attr = second.get("d")
    if d_attr is None:
        raise ValueError("inner element missing 'd' attribute")
    if len(d_attr) < 9:
        raise ValueError(f"'d' attribute too short: {d_attr!r}")

    body = d_attr[9:]
    pieces = body.split("C")
    out = []
    for p in pieces:
        cleaned = constants.NON_DIGIT_RE.sub(" ", p).strip()
        if not cleaned:
            out.append(None)
            continue
        out.append([int(f) for f in cleaned.split()])
    return out


def get_ondemand_file_url(home_html: str) -> str:
    idx_match = constants.ONDEMAND_FILE_RE.search(home_html)
    if not idx_match:
        raise ValueError("ondemand file index not found in home page")
    hash_re = re.compile(constants.ONDEMAND_HASH_FORMAT % re.escape(idx_match.group(1)))
    hash_match = hash_re.search(home_html)
    if not hash_match:
        raise ValueError("ondemand file hash not found")
    return constants.ONDEMAND_FILE_URL.replace("{filename}", hash_match.group(1))
