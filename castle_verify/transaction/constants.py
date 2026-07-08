import re

DEFAULT_KEYWORD = "obfiowerehiring"
ADDITIONAL_RANDOM_NUMBER = 3
ONDEMAND_FILE_URL = "https://abs.twimg.com/responsive-web/client-web/ondemand.s.{filename}a.js"
TIME_EPOCH_MS = 1682924400000  # 2023-05-01T07:00:00Z

INDICES_RE = re.compile(r"(\(\w{1}\[(\d{1,2})\],\s*16\))+")
ONDEMAND_FILE_RE = re.compile(r',(\d+):["\']ondemand\.s["\']')
ONDEMAND_HASH_FORMAT = r',%s:"([0-9a-f]+)"'
NON_DIGIT_RE = re.compile(r"[^\d]+")
STRIP_DOT_DASH_RE = re.compile(r"[.\-]")
