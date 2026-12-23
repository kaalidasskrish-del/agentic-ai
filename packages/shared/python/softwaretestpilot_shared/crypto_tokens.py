import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken


def fernet_from_secret(secret: str) -> Fernet:
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_secret(secret: str, plaintext: str) -> str:
    return fernet_from_secret(secret).encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(secret: str, ciphertext: str) -> str:
    try:
        return fernet_from_secret(secret).decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt stored credential.") from exc
