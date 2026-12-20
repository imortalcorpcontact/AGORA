import hashlib

from argon2 import PasswordHasher

from agora_api.auth import _needs_password_rehash, _password_hash, _verify_password


def test_new_password_hashes_use_argon2id() -> None:
    stored = _password_hash("Correct-Horse-Battery-42!")
    assert stored.startswith("$argon2id$")
    assert _verify_password("Correct-Horse-Battery-42!", stored)
    assert not _verify_password("wrong-password", stored)
    assert not _needs_password_rehash(stored)


def test_legacy_pbkdf2_password_is_verified_and_marked_for_upgrade() -> None:
    password = "Legacy-Password-42!"
    salt = bytes.fromhex("00112233445566778899aabbccddeeff")
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    stored = "pbkdf2_sha256$310000$" + salt.hex() + "$" + digest.hex()

    assert _verify_password(password, stored)
    assert not _verify_password("incorrect", stored)
    assert _needs_password_rehash(stored)


def test_argon2id_hash_uses_current_parameters() -> None:
    old_hash = PasswordHasher(time_cost=1, memory_cost=8_192, parallelism=1).hash("Example-Password-42!")
    assert _verify_password("Example-Password-42!", old_hash)
    assert _needs_password_rehash(old_hash)
