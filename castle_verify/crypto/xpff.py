# castle_verify/crypto/xpff.py
import hashlib
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class XPFFGenerator:
    def __init__(self, base_key: str):
        self.base_key = base_key

    def _derive_key(self, guest_id: str) -> bytes:
        return hashlib.sha256((self.base_key + guest_id).encode("utf-8")).digest()

    def generate(self, plaintext: str, guest_id: str) -> str:
        nonce = os.urandom(12)
        return self.generate_with_nonce(plaintext, guest_id, nonce)

    def generate_with_nonce(self, plaintext: str, guest_id: str, nonce: bytes) -> str:
        if len(nonce) != 12:
            raise ValueError(f"nonce must be 12 bytes, got {len(nonce)}")
        key = self._derive_key(guest_id)
        ct = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), None)
        return (nonce + ct).hex()

    def decode(self, hex_string: str, guest_id: str) -> str:
        raw = bytes.fromhex(hex_string)
        if len(raw) < 12 + 16:
            raise ValueError("xpff payload too short")
        nonce, ct_tag = raw[:12], raw[12:]
        key = self._derive_key(guest_id)
        pt = AESGCM(key).decrypt(nonce, ct_tag, None)
        return pt.decode("utf-8")
