from __future__ import annotations
import random
import re
from dataclasses import dataclass, field

STATIC_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36"
)
STATIC_SEC_CH_UA = '"Google Chrome";v="147", "Not.A/Brand";v="8", "Chromium";v="147"'
STATIC_SEC_CH_UA_ARCH = '"x86"'
STATIC_SEC_CH_UA_MOBILE = "?0"
STATIC_SEC_CH_UA_MODEL = '""'
STATIC_SEC_CH_UA_PLATFORM = '"Windows"'
STATIC_SEC_CH_UA_FULL_PLATFORM = '"19.0.0"'

_BROWSER_BRANDS = {"chrome": "Google Chrome", "brave": "Brave", "edge": "Microsoft Edge"}

_ANDROID_DEVICES = [
    ("Pixel 9", "15"), ("Pixel 8", "14"), ("Pixel 8 Pro", "14"),
    ("SM-S936B", "15"), ("SM-S926B", "14"), ("SM-S928B", "15"),
    ("SM-A556B", "14"), ("SM-G991B", "13"),
]
_IOS_VERSIONS = ["18_3", "18_2", "18_1", "17_7", "17_6"]
_MACOS_VERSIONS = ["10_15_7"]
_WINDOWS_VERSIONS = ["10.0.0", "15.0.0", "19.0.0"]
_PLATFORM_BROWSERS = {
    "Windows": ["chrome", "brave", "edge"],
    "macOS": ["chrome", "safari", "brave"],
    "iOS": ["safari", "chrome"],
    "Android": ["chrome", "brave"],
}
_GREASE_CHARS = [" ", "(", ":", "-", ".", "/", ")", ";", "=", "?", "_"]
_GREASE_VERSIONS = ["8", "99", "24"]

_UA_CHROME_VER_RE = re.compile(r"Chrome/(\d+)\.")
_UA_CRIOS_VER_RE = re.compile(r"CriOS/(\d+)\.")
_UA_EDG_VER_RE = re.compile(r"Edg(?:A)?/(\d+)\.")
_UA_SAFARI_VER_RE = re.compile(r"Version/(\d+)\.")
_UA_IOS_VERSION_RE = re.compile(r"iPhone OS (\d+_\d+(?:_\d+)?)")
_UA_MAC_VERSION_RE = re.compile(r"Mac OS X (\d+[_.]\d+(?:[_.]\d+)?)")
_UA_ANDROID_VER_RE = re.compile(r"Android (\d+(?:\.\d+)*)")
_UA_ANDROID_DEV_RE = re.compile(r"Android [^;]+;\s*([^)]+?)\)")


@dataclass
class BrowserInfo:
    browser_type: str = ""
    version: int = 0
    patch: int = 0
    build: int = 0
    platform: str = ""
    platform_version: str = ""
    architecture: str = ""
    bitness: str = ""
    mobile: bool = False
    device_model: str = ""
    mode: str = ""
    custom_headers: dict = field(default_factory=dict)

    def accept_language(self) -> str:
        return "en-US,en;q=0.9"

    def is_ios(self) -> bool:
        return self.platform == "iOS"

    def _fill_platform_defaults(self) -> None:
        if self.mode == "static":
            return
        valid = _PLATFORM_BROWSERS.get(self.platform, ["chrome"])
        if self.browser_type not in valid:
            self.browser_type = random.choice(valid)
        if self.platform == "Windows":
            self.architecture = self.architecture or "x86"
            self.bitness = self.bitness or "64"
            self.platform_version = self.platform_version or random.choice(_WINDOWS_VERSIONS)
            self.mobile = False
        elif self.platform == "macOS":
            self.architecture = self.architecture or random.choice(["x86", "arm"])
            self.bitness = self.bitness or "64"
            self.platform_version = self.platform_version or random.choice(_MACOS_VERSIONS)
            self.mobile = False
        elif self.platform == "iOS":
            self.platform_version = self.platform_version or random.choice(_IOS_VERSIONS)
            self.mobile = True
            self.architecture = ""
            self.bitness = ""
        elif self.platform == "Android":
            device, ver = random.choice(_ANDROID_DEVICES)
            self.device_model = self.device_model or device
            self.platform_version = self.platform_version or ver
            self.mobile = True
            self.architecture = ""
            self.bitness = ""

    def brand_name(self) -> str:
        return _BROWSER_BRANDS.get(self.browser_type, "Google Chrome")

    def sec_ch_ua_mobile(self) -> str:
        return "?1" if self.mobile else "?0"

    def user_agent(self) -> str:
        if self.mode == "static" and self.version == 147 and self.platform == "Windows" and self.browser_type == "chrome":
            return STATIC_USER_AGENT
        if self.platform == "Windows":
            base = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)"
            if self.browser_type == "edge":
                return f"{base} Chrome/{self.version}.0.0.0 Safari/537.36 Edg/{self.version}.0.0.0"
            return f"{base} Chrome/{self.version}.0.0.0 Safari/537.36"
        if self.platform == "macOS":
            if self.browser_type == "safari":
                safari_ver = random.choice(["18.3", "17.6"])
                return (f"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
                        f"(KHTML, like Gecko) Version/{safari_ver} Safari/605.1.15")
            base = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko)"
            if self.browser_type == "edge":
                return f"{base} Chrome/{self.version}.0.0.0 Safari/537.36 Edg/{self.version}.0.0.0"
            return f"{base} Chrome/{self.version}.0.0.0 Safari/537.36"
        if self.platform == "iOS":
            ios_ver = self.platform_version
            if self.browser_type == "chrome":
                return (f"Mozilla/5.0 (iPhone; CPU iPhone OS {ios_ver} like Mac OS X) "
                        f"AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/{self.version}.0.6917.56 "
                        f"Mobile/15E148 Safari/604.1")
            safari_ver = ios_ver.replace("_", ".")
            return (f"Mozilla/5.0 (iPhone; CPU iPhone OS {ios_ver} like Mac OS X) "
                    f"AppleWebKit/605.1.15 (KHTML, like Gecko) Version/{safari_ver} "
                    f"Mobile/15E148 Safari/604.1")
        if self.platform == "Android":
            base = f"Mozilla/5.0 (Linux; Android {self.platform_version}; {self.device_model}) AppleWebKit/537.36 (KHTML, like Gecko)"
            if self.browser_type == "edge":
                return f"{base} Chrome/{self.version}.0.6917.65 Mobile Safari/537.36 EdgA/{self.version}.0.0.0"
            return f"{base} Chrome/{self.version}.0.6917.65 Mobile Safari/537.36"
        return (f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                f"(KHTML, like Gecko) Chrome/{self.version}.0.0.0 Safari/537.36")

    def _grease_seed(self) -> int:
        return 0 if self.version < 0 else self.version

    def _greased_brand_version(self, version_type: str) -> tuple[str, str]:
        seed = self._grease_seed()
        greased_major = _GREASE_VERSIONS[seed % len(_GREASE_VERSIONS)]
        brand = ("Not" + _GREASE_CHARS[seed % len(_GREASE_CHARS)] + "A"
                 + _GREASE_CHARS[(seed + 1) % len(_GREASE_CHARS)] + "Brand")
        if version_type == "full":
            return brand, greased_major + ".0.0.0"
        return brand, greased_major

    @staticmethod
    def _random_order(seed: int, size: int) -> list[int]:
        if size == 2:
            return [seed % size, (seed + 1) % size]
        if size == 3:
            orders = [(0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)]
            return list(orders[seed % len(orders)])
        if size == 4:
            orders = [
                (0, 1, 2, 3), (0, 1, 3, 2), (0, 2, 1, 3), (0, 2, 3, 1), (0, 3, 1, 2), (0, 3, 2, 1),
                (1, 0, 2, 3), (1, 0, 3, 2), (1, 2, 0, 3), (1, 2, 3, 0), (1, 3, 0, 2), (1, 3, 2, 0),
                (2, 0, 1, 3), (2, 0, 3, 1), (2, 1, 0, 3), (2, 1, 3, 0), (2, 3, 0, 1), (2, 3, 1, 0),
                (3, 0, 1, 2), (3, 0, 2, 1), (3, 1, 0, 2), (3, 1, 2, 0), (3, 2, 0, 1), (3, 2, 1, 0),
            ]
            return list(orders[seed % len(orders)])
        return list(range(size))

    def _shuffle_brand_list(self, brands: list[tuple[str, str]]) -> list[tuple[str, str]]:
        order = self._random_order(self._grease_seed(), len(brands))
        out: list[tuple[str, str] | None] = [None] * len(brands)
        for i, pos in enumerate(order):
            out[pos] = brands[i]
        return out  # type: ignore[return-value]

    def sec_ch_ua(self) -> str:
        if self.mode == "static" and self.version == 147 and self.browser_type == "chrome":
            return STATIC_SEC_CH_UA
        if self.browser_type == "safari" or self.platform == "iOS":
            return ""
        grease_brand, grease_ver = self._greased_brand_version("major")
        brands = [(grease_brand, grease_ver), ("Chromium", str(self.version))]
        if self.brand_name():
            brands.append((self.brand_name(), str(self.version)))
        brands = self._shuffle_brand_list(brands)
        return ", ".join(f'"{name}";v="{ver}"' for name, ver in brands)

    def sec_ch_ua_full_version_list(self) -> str:
        if self.mode == "static" and self.version == 147 and self.browser_type == "chrome":
            return STATIC_SEC_CH_UA
        if self.browser_type == "safari" or self.platform == "iOS":
            return ""
        full_ver = f"{self.version}.0.{self.build}.{self.patch}"
        grease_brand, grease_full_ver = self._greased_brand_version("full")
        brands = [(grease_brand, grease_full_ver), ("Chromium", full_ver)]
        if self.brand_name():
            brands.append((self.brand_name(), full_ver))
        brands = self._shuffle_brand_list(brands)
        return ", ".join(f'"{name}";v="{ver}"' for name, ver in brands)

    def sec_ch_ua_platform(self) -> str:
        return f'"{self.platform}"'

    def apply_user_agent(self, ua: str) -> bool:
        ua = ua.strip()
        if not ua:
            return False

        if "Windows NT" in ua:
            platform = "Windows"
        elif "iPhone" in ua or "iPad" in ua:
            platform = "iOS"
        elif "Android" in ua:
            platform = "Android"
        elif "Macintosh" in ua or "Mac OS X" in ua:
            platform = "macOS"
        else:
            return False

        browser = ""
        version = 0
        if (m := _UA_EDG_VER_RE.search(ua)):
            browser, version = "edge", int(m.group(1))
        elif "OPR/" in ua:
            browser = "chrome"
        elif "Brave" in ua:
            browser = "brave"
        elif (m := _UA_CRIOS_VER_RE.search(ua)):
            browser, version = "chrome", int(m.group(1))
        elif (m := _UA_CHROME_VER_RE.search(ua)):
            browser, version = "chrome", int(m.group(1))
        elif (m := _UA_SAFARI_VER_RE.search(ua)) and platform in ("macOS", "iOS"):
            browser, version = "safari", int(m.group(1))
        else:
            return False

        self.mode = "random"
        self.platform = platform
        self.browser_type = browser
        if version > 0:
            self.version = version
        self.patch = 0
        self.build = 0
        self.platform_version = ""
        self.architecture = ""
        self.bitness = ""
        self.mobile = False
        self.device_model = ""

        if platform == "iOS":
            if (m := _UA_IOS_VERSION_RE.search(ua)):
                self.platform_version = m.group(1)
        elif platform == "macOS":
            if (m := _UA_MAC_VERSION_RE.search(ua)):
                self.platform_version = m.group(1).replace(".", "_")
        elif platform == "Android":
            if (m := _UA_ANDROID_VER_RE.search(ua)):
                self.platform_version = m.group(1)
            if (m := _UA_ANDROID_DEV_RE.search(ua)):
                self.device_model = m.group(1).strip()
        elif platform == "Windows":
            self.platform_version = "19.0.0"
            self.architecture = "x86"
            self.bitness = "64"

        self._fill_platform_defaults()
        return True


def _weighted_platform() -> str:
    return "Windows" if random.random() < 0.55 else "iOS"


def generate_browser_info(mode: str, platform: str, browser: str, version: int) -> BrowserInfo:
    if mode == "static":
        v = version or 147
        plat = platform or "Windows"
        bt = browser or ("safari" if plat == "iOS" else "chrome")
        return BrowserInfo(
            browser_type=bt, version=v, patch=0, build=0, platform=plat,
            platform_version="19.0.0", architecture="x86", bitness="64", mode="static",
        )

    versions = [141, 142, 143, 144, 145, 146, 147]
    bi = BrowserInfo(
        browser_type=random.choice(["chrome", "brave", "edge"]),
        version=random.choice(versions),
        patch=random.randrange(100),
        build=6000 + random.randrange(1000),
        platform=_weighted_platform(),
        mode="random",
    )
    if platform:
        bi.platform = platform
    if browser:
        bi.browser_type = browser
    if version:
        bi.version = version
    bi._fill_platform_defaults()
    return bi
