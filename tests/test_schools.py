import pytest
from cryptography.fernet import InvalidToken

from app.crypto import decrypt, encrypt
from app.schools import create_school, decrypt_token, get_school


def test_token_roundtrip_and_no_plaintext(session):
    key = "test-secret"
    s = create_school(session, "Школа", "123:ABC", key)
    assert s.bot_token_enc != "123:ABC"
    assert "123:ABC" not in s.bot_token_enc
    assert decrypt_token(s, key) == "123:ABC"


def test_encrypt_is_not_deterministic():
    key = "k"
    assert encrypt("123:ABC", key) != encrypt("123:ABC", key)


def test_wrong_key_raises():
    token = encrypt("123:ABC", "key-one")
    with pytest.raises(InvalidToken):
        decrypt(token, "key-two")


def test_get_school_returns_none_for_missing(session):
    assert get_school(session, 999) is None
