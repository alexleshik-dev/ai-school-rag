import base64
import hashlib

from cryptography.fernet import Fernet


def _fernet(key: str) -> Fernet:
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt(value: str, key: str) -> str:
    return _fernet(key).encrypt(value.encode("utf-8")).decode("ascii")


def decrypt(token: str, key: str) -> str:
    return _fernet(key).decrypt(token.encode("ascii")).decode("utf-8")
