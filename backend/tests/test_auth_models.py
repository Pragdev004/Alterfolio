"""Feature 034: the stored shape of an account, a one-time code challenge and a session."""
from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.auth import AuthSession, OtpChallenge
from app.models.user import User
from tests.conftest import T0, USER_A

LATER = T0 + timedelta(minutes=10)


def test_a_new_user_gets_the_same_defaults_as_the_frontend_profile(session):
    user = session.get(User, USER_A)
    assert (user.phone, user.email, user.display_name, user.investor_label, user.avatar_initials, user.last_login_at) == (None,) * 6
    assert (user.theme_preference, user.reduced_motion, user.default_landing_view) == ("dark", False, "/overview")


def test_users_table_never_holds_a_pan_a_cas_password_a_code_or_a_token():
    names = {c.name for c in User.__table__.columns}
    assert names == {"id", "created_at", "phone", "email", "display_name", "investor_label", "avatar_initials",
                     "theme_preference", "reduced_motion", "default_landing_view", "last_login_at"}
    for banned in ("pan", "password", "cas", "otp", "code", "token", "secret"):
        assert not any(banned in n for n in names), banned


def test_challenge_and_session_tables_hold_only_hashes():
    assert {c.name for c in OtpChallenge.__table__.columns} == {
        "id", "channel", "identifier_hash", "code_hash", "created_at", "expires_at", "attempts", "consumed_at"}
    assert {c.name for c in AuthSession.__table__.columns} == {"id", "user_id", "token_hash", "created_at", "expires_at", "revoked_at"}


def test_a_phone_number_and_an_email_each_belong_to_one_user(session):
    session.add(User(id=UUID(int=0x101), phone="+919876543210", email="a@gmail.com"))
    session.commit()
    session.add(User(id=UUID(int=0x102), phone="+919876543210"))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()
    session.add(User(id=UUID(int=0x103), email="a@gmail.com"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_many_users_may_have_no_phone_and_no_email(session):
    session.add_all([User(id=UUID(int=i)) for i in (0x111, 0x112, 0x113)])
    session.flush()  # NULLs are distinct: only the local user starts without either


def test_a_session_belongs_to_a_real_user_and_its_token_hash_is_unique(session):
    row = dict(created_at=T0, expires_at=LATER, revoked_at=None)
    session.add(AuthSession(id=UUID(int=21), user_id=USER_A, token_hash="a" * 64, **row))
    session.flush()
    session.add(AuthSession(id=UUID(int=22), user_id=USER_A, token_hash="a" * 64, **row))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()
    session.add(AuthSession(id=UUID(int=23), user_id=UUID(int=999), token_hash="b" * 64, **row))
    with pytest.raises(IntegrityError):
        session.flush()


def test_a_challenge_round_trips_with_aware_utc_times(session):
    session.add(OtpChallenge(id=UUID(int=31), channel="phone", identifier_hash="i" * 64, code_hash="c" * 64, created_at=T0, expires_at=LATER))
    session.commit()
    row = Session.get(session, OtpChallenge, UUID(int=31))
    assert row.attempts == 0 and row.consumed_at is None
    assert row.expires_at == LATER and row.expires_at.tzinfo is not None and isinstance(row.created_at, datetime)
    assert row.created_at.utcoffset() == timezone.utc.utcoffset(None)
