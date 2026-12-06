"""Feature 034: account, challenge and session persistence. Nothing here knows about hashing or limits; the service does."""
from datetime import timedelta
from uuid import UUID

from app.domain.auth import Channel
from app.repositories.auth_repository import AccountRepository, OtpRepository, SessionRepository
from tests.conftest import T0, USER_A, USER_B

NOW = T0 + timedelta(hours=1)


def challenge(repo, n, *, ident="i1", created=NOW, expires=None, channel="phone"):
    return repo.add(id=UUID(int=0x200 + n), channel=channel, identifier_hash=ident, code_hash="c" * 64,
                    created_at=created, expires_at=expires or created + timedelta(minutes=10))


# ---- accounts --------------------------------------------------------------------------------------------------------

def test_an_account_is_found_by_phone_or_by_email(session):
    repo = AccountRepository(session)
    repo.create(UUID(int=0x301), Channel.PHONE, "+919876543210", initials="IN", now=NOW)
    repo.create(UUID(int=0x302), Channel.EMAIL, "asha@gmail.com", initials="AS", now=NOW)
    assert repo.by_identifier(Channel.PHONE, "+919876543210").id == UUID(int=0x301)
    assert repo.by_identifier(Channel.EMAIL, "asha@gmail.com").id == UUID(int=0x302)
    assert repo.by_identifier(Channel.PHONE, "+919999999999") is None
    assert repo.by_identifier(Channel.EMAIL, "none@gmail.com") is None


def test_creating_an_account_stores_the_first_sign_in_and_the_given_names(session):
    repo = AccountRepository(session)
    user = repo.create(UUID(int=0x303), Channel.EMAIL, "a@gmail.com", initials="AK", now=NOW, display_name="Asha K", investor_label="Long-term")
    assert (user.email, user.phone, user.display_name, user.investor_label, user.avatar_initials, user.last_login_at) == (
        "a@gmail.com", None, "Asha K", "Long-term", "AK", NOW)


def test_the_local_user_is_claimed_once_and_only_while_it_has_no_identity(session):
    repo = AccountRepository(session)
    assert repo.claim_unowned(USER_A, Channel.PHONE, "+919876543210", now=NOW) is True
    assert repo.get(USER_A).phone == "+919876543210" and repo.get(USER_A).last_login_at == NOW
    assert repo.claim_unowned(USER_A, Channel.EMAIL, "other@gmail.com", now=NOW) is False  # already owned
    assert repo.get(USER_A).email is None


def test_claiming_a_missing_user_does_nothing(session):
    assert AccountRepository(session).claim_unowned(UUID(int=0xFFFF), Channel.PHONE, "+919876543210", now=NOW) is False


def test_a_profile_update_changes_only_that_user(session):
    repo = AccountRepository(session)
    repo.update(USER_A, display_name="Asha", theme_preference="light", reduced_motion=True, default_landing_view="/holdings")
    a, b = repo.get(USER_A), repo.get(USER_B)
    assert (a.display_name, a.theme_preference, a.reduced_motion, a.default_landing_view) == ("Asha", "light", True, "/holdings")
    assert (b.display_name, b.theme_preference, b.reduced_motion, b.default_landing_view) == (None, "dark", False, "/overview")


def test_an_update_cannot_touch_identity_columns(session):
    repo = AccountRepository(session)
    for field in ("phone", "email", "id", "created_at"):
        try:
            repo.update(USER_A, **{field: "x"})
        except ValueError:
            continue
        raise AssertionError(f"{field} must not be updatable here")


def test_touch_login_records_the_time(session):
    repo = AccountRepository(session)
    repo.touch_login(USER_B, NOW)
    assert repo.get(USER_B).last_login_at == NOW


# ---- challenges ------------------------------------------------------------------------------------------------------

def test_the_latest_open_challenge_is_the_newest_unconsumed_unexpired_one(session):
    repo = OtpRepository(session)
    challenge(repo, 1, created=NOW - timedelta(minutes=5))
    newest = challenge(repo, 2, created=NOW - timedelta(minutes=1))
    challenge(repo, 3, ident="someone-else", created=NOW)
    assert repo.latest_open("i1", NOW).id == newest.id
    assert repo.latest_open("i1", NOW + timedelta(minutes=10)) is None  # both expired by then


def test_retiring_marks_every_open_challenge_for_that_identifier_only(session):
    repo = OtpRepository(session)
    challenge(repo, 1)
    other = challenge(repo, 2, ident="i2")
    repo.retire_open("i1", NOW)
    assert repo.latest_open("i1", NOW) is None
    assert repo.latest_open("i2", NOW).id == other.id


def test_sends_are_counted_per_identifier_inside_a_window(session):
    repo = OtpRepository(session)
    challenge(repo, 1, created=NOW - timedelta(minutes=90))
    challenge(repo, 2, created=NOW - timedelta(minutes=30))
    challenge(repo, 3, created=NOW - timedelta(minutes=2))
    challenge(repo, 4, ident="i2", created=NOW)
    assert repo.send_times_since("i1", NOW - timedelta(hours=1)) == [NOW - timedelta(minutes=30), NOW - timedelta(minutes=2)]
    assert repo.send_times_since("nobody", NOW - timedelta(hours=1)) == []


def test_attempts_and_consumption_are_recorded(session):
    repo = OtpRepository(session)
    row = challenge(repo, 1)
    repo.record_attempt(row)
    repo.record_attempt(row)
    assert row.attempts == 2
    repo.consume(row, NOW)
    assert row.consumed_at == NOW and repo.latest_open("i1", NOW) is None


def test_old_challenges_are_purged_and_recent_ones_kept(session):
    repo = OtpRepository(session)
    challenge(repo, 1, created=NOW - timedelta(days=3))
    kept = challenge(repo, 2, created=NOW - timedelta(hours=2))
    assert repo.purge_older_than(NOW - timedelta(days=1)) == 1
    assert repo.latest_open("i1", NOW - timedelta(hours=2)).id == kept.id


# ---- sessions --------------------------------------------------------------------------------------------------------

def test_a_session_is_found_by_token_hash_while_active_and_resolves_to_its_user(session):
    repo = SessionRepository(session)
    repo.add(id=UUID(int=0x401), user_id=USER_A, token_hash="a" * 64, created_at=NOW, expires_at=NOW + timedelta(days=30))
    repo.add(id=UUID(int=0x402), user_id=USER_B, token_hash="b" * 64, created_at=NOW, expires_at=NOW + timedelta(days=30))
    assert repo.active_by_hash("a" * 64, NOW).user_id == USER_A
    assert repo.active_by_hash("b" * 64, NOW).user_id == USER_B
    assert repo.active_by_hash("c" * 64, NOW) is None


def test_an_expired_or_revoked_session_is_not_active(session):
    repo = SessionRepository(session)
    repo.add(id=UUID(int=0x403), user_id=USER_A, token_hash="d" * 64, created_at=NOW, expires_at=NOW + timedelta(days=1))
    assert repo.active_by_hash("d" * 64, NOW + timedelta(days=1)) is None  # the instant of expiry already refuses
    repo.add(id=UUID(int=0x404), user_id=USER_A, token_hash="e" * 64, created_at=NOW, expires_at=NOW + timedelta(days=30))
    assert repo.revoke("e" * 64, NOW) is True
    assert repo.active_by_hash("e" * 64, NOW) is None
    assert repo.revoke("e" * 64, NOW) is False  # nothing left to revoke
    assert repo.revoke("f" * 64, NOW) is False
