"""Feature 034: the pure rules for sign-in (phone and email shape, masking, hashing, limits). No I/O, no clock."""
from datetime import timedelta
from uuid import UUID

import pytest

from app.domain import auth

CID = UUID(int=0x77)


@pytest.mark.parametrize("raw", ["9876543210", "+919876543210", "919876543210", "09876543210", " +91 98765-43210 ", "+91 (98765) 43210"])
def test_an_indian_mobile_is_normalised_to_e164(raw):
    assert auth.normalise_phone(raw) == "+919876543210"


@pytest.mark.parametrize("raw", ["", "12345", "5876543210", "98765432101", "+14155550123", "+91 98765 4321", "98765abcde", "+9198765432100", "٩٨٧٦٥٤٣٢١٠"])
def test_anything_else_is_not_a_mobile(raw):
    assert auth.normalise_phone(raw) is None


@pytest.mark.parametrize("raw,expected", [("Asha.K@Gmail.com", "asha.k@gmail.com"), ("  a+tag@gmail.com ", "a+tag@gmail.com"), ("x@sub.example.in", "x@sub.example.in")])
def test_an_email_is_trimmed_and_lower_cased(raw, expected):
    assert auth.normalise_email(raw) == expected


@pytest.mark.parametrize("raw", ["", "plain", "a@b", "@gmail.com", "a@@gmail.com", "a b@gmail.com", "a@gmail..com", "a@-gmail.com", ("x" * 250) + "@gmail.com", "a@gmail.com\r\nBcc: z@z.com"])
def test_a_bad_email_is_rejected(raw):
    assert auth.normalise_email(raw) is None


def test_masking_never_shows_the_whole_identifier():
    assert auth.mask_phone("+919876543210") == "+91 ******3210"
    assert auth.mask_email("asha.k@gmail.com") == "a***@gmail.com"
    assert auth.mask_email("a@gmail.com") == "a***@gmail.com"
    assert auth.mask_identifier(auth.Channel.PHONE, "+919876543210") == "+91 ******3210"
    assert auth.mask_identifier(auth.Channel.EMAIL, "asha.k@gmail.com") == "a***@gmail.com"


def test_hashes_bind_the_secret_the_challenge_and_the_code_and_never_hold_the_code():
    h = auth.hash_code("s1", CID, "123456")
    assert len(h) == 64 and "123456" not in h
    assert h == auth.hash_code("s1", CID, "123456")
    assert h != auth.hash_code("s2", CID, "123456")
    assert h != auth.hash_code("s1", UUID(int=0x78), "123456")
    assert h != auth.hash_code("s1", CID, "123457")
    assert auth.hash_identifier("s1", "+919876543210") != auth.hash_identifier("s1", "+919876543211")
    assert "9876543210" not in auth.hash_identifier("s1", "+919876543210")


def test_a_session_token_is_stored_only_as_its_sha256():
    assert auth.hash_token("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_the_limits_match_the_spec():
    assert auth.OTP_LENGTH == 6 and auth.MAX_ATTEMPTS == 5 and auth.MAX_SENDS_PER_HOUR == 5
    assert auth.OTP_TTL == timedelta(minutes=10) and auth.RESEND_COOLDOWN == timedelta(seconds=60) and auth.SESSION_TTL == timedelta(days=30)


@pytest.mark.parametrize("code,ok", [("123456", True), ("000000", True), ("12345", False), ("1234567", False), ("12345a", False), (" 123456", False), ("", False)])
def test_a_code_is_exactly_six_digits(code, ok):
    assert auth.is_valid_code(code) is ok


@pytest.mark.parametrize("value,expected", [("  Asha K  ", "Asha K"), ("", None), ("   ", None), (None, None)])
def test_a_display_name_is_trimmed_and_blank_means_unset(value, expected):
    assert auth.clean_name(value, max_length=40) == expected


@pytest.mark.parametrize("value", ["x" * 41, "bad\x00name", "line\nbreak", "tab\tchar"])
def test_a_display_name_that_is_too_long_or_has_control_characters_is_rejected(value):
    with pytest.raises(ValueError):
        auth.clean_name(value, max_length=40)


def test_the_profile_choices_match_the_frontend():
    assert auth.THEMES == ("dark", "light", "system")
    assert auth.LANDINGS == ("/overview", "/holdings", "/sources")
