from agora_api.auth import _password_hash, _verify_password


def test_password_hash_is_salted_and_verifiable() -> None:
    first = _password_hash("Correct-Horse-Battery-123")
    second = _password_hash("Correct-Horse-Battery-123")
    assert first != second
    assert _verify_password("Correct-Horse-Battery-123", first)
    assert not _verify_password("wrong-password", first)
