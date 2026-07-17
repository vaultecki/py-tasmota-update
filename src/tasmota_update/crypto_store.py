"""Encrypted on-disk storage for device credentials and default config.

The plaintext (a JSON-serialized :class:`~tasmota_update.models.StoreData`)
is encrypted with :class:`nacl.secret.SecretBox` (XSalsa20-Poly1305). The
symmetric key is derived from a user-supplied master password with Argon2id
via ``nacl.pwhash`` (PyNaCl's libsodium bindings already ship Argon2id, so
no separate Argon2 dependency is needed) so the password itself is never
stored anywhere.
"""

from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass
from pathlib import Path

import nacl.exceptions
import nacl.pwhash
import nacl.utils
from nacl.secret import SecretBox

from tasmota_update.models import StoreData

DEFAULT_STORE_PATH = Path.home() / ".config" / "py-tasmota-update" / "devices.enc"

_STORE_VERSION = 1
_SALT_LEN = nacl.pwhash.argon2id.SALTBYTES
_KEY_LEN = SecretBox.KEY_SIZE

# Argon2id cost parameters. MODERATE is a deliberate balance: strong enough
# for a locally stored secret, fast enough (well under a second) that the
# password prompt on every app start / save stays snappy.
_OPSLIMIT = nacl.pwhash.argon2id.OPSLIMIT_MODERATE
_MEMLIMIT = nacl.pwhash.argon2id.MEMLIMIT_MODERATE


class StoreError(Exception):
    """Raised when the store file is missing, malformed or unreadable."""


@dataclass(slots=True)
class _KdfParams:
    salt: bytes
    opslimit: int = _OPSLIMIT
    memlimit: int = _MEMLIMIT

    def to_dict(self) -> dict[str, int | str]:
        return {
            "salt": base64.b64encode(self.salt).decode("ascii"),
            "opslimit": self.opslimit,
            "memlimit": self.memlimit,
        }

    @staticmethod
    def from_dict(data: dict[str, object]) -> _KdfParams:
        try:
            salt = base64.b64decode(str(data["salt"]))
            return _KdfParams(
                salt=salt,
                opslimit=int(str(data.get("opslimit", _OPSLIMIT))),
                memlimit=int(str(data.get("memlimit", _MEMLIMIT))),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise StoreError("Malformed KDF parameters in store file") from exc


def _derive_key(master_password: str, params: _KdfParams) -> bytes:
    return nacl.pwhash.argon2id.kdf(
        _KEY_LEN,
        master_password.encode("utf-8"),
        params.salt,
        opslimit=params.opslimit,
        memlimit=params.memlimit,
    )


def create_empty_store() -> StoreData:
    """Return a fresh, empty store (no devices, blank default config)."""
    return StoreData()


def store_exists(path: Path = DEFAULT_STORE_PATH) -> bool:
    return path.is_file()


def load_store(master_password: str, path: Path = DEFAULT_STORE_PATH) -> StoreData:
    """Decrypt and parse the store file.

    Raises:
        StoreError: if the file is missing, malformed, or the password is wrong.
    """
    if not path.is_file():
        raise StoreError(f"Store file not found: {path}")

    try:
        envelope = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise StoreError(f"Could not read store file: {exc}") from exc

    try:
        kdf_params = _KdfParams.from_dict(envelope["kdf"])
        encrypted = base64.b64decode(str(envelope["encrypted"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise StoreError("Malformed store file") from exc

    key = _derive_key(master_password, kdf_params)
    box = SecretBox(key)
    try:
        plaintext = box.decrypt(encrypted)
    except nacl.exceptions.CryptoError as exc:
        raise StoreError("Wrong master password or corrupted store file") from exc

    try:
        parsed = json.loads(plaintext.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise StoreError("Decrypted store file is not valid JSON") from exc

    return StoreData.from_dict(parsed)


def save_store(data: StoreData, master_password: str, path: Path = DEFAULT_STORE_PATH) -> None:
    """Encrypt ``data`` and atomically write it to ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)

    salt = nacl.utils.random(_SALT_LEN)
    kdf_params = _KdfParams(salt=salt)
    key = _derive_key(master_password, kdf_params)
    box = SecretBox(key)

    plaintext = json.dumps(data.to_dict()).encode("utf-8")
    encrypted = box.encrypt(plaintext)

    envelope = {
        "version": _STORE_VERSION,
        "kdf": kdf_params.to_dict(),
        "encrypted": base64.b64encode(bytes(encrypted)).decode("ascii"),
    }

    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(envelope), encoding="utf-8")
    os.replace(tmp_path, path)
