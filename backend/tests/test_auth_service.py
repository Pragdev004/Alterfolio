"""Feature 034: the sign-in rules end to end at the service level (a fake sender, a clock that only moves when told)."""
from itertools import count
from uuid import UUID

import pytest
from sqlalchemy import select, text

from app.domain.auth import Channel, OtpDeliveryError
from app.models.auth import AuthSession, OtpChallenge
from app.services.auth import AuthError, AuthService
from tests.auth_helpers import SECRET, FakeSender, MutableClock
from tests.conftest import USER_A, USER_B

PHONE = "9876543210"
E164 = "+919876543210"
GENERIC = "That code is not valid or has expired. Ask for a new one."


@pytest.fixture
def sender():
    return FakeSender()


@pytest.fixture
def now():
    return MutableClock()


@pytest.fixture
def service(session, sender, now):
    ids = count(1)
    return AuthService.for_session(session, sender=sender, secret=SECRET, clock=now, id_factory=lambda: UUID(int=0x5000 + next(ids)),
                                   local_user_id=USER_A)


def sign_in(service, sender, raw=PHONE, channel=Channel.PHONE, **kw):
    service.request_otp(channel, raw)
    return service.verify_otp(channel, raw, sender.last_code, **kw)


# ---- asking for a code -----------------------------------------------------------------------------------------------

def test_a_code_goes_to_the_normalised_phone_and_the_answer_hides_most_of_it(service, sender):
    result = service.request_otp(Channel.PHONE, " 98765-43210 ")
    channel, to, code = sender.sent[0]
    assert (channel, to) == (Channel.PHONE, E164) and len(code) == 6 and code.isdigit()
    assert (result.masked, result.expires_in_seconds, result.resend_after_seconds, result.dev_mode) == ("+91 ******3210", 600, 60, False)


def test_an_email_is_lower_cased_before_sending(service, sender):
    service.request_otp(Channel.EMAIL, "Asha@Gmail.COM")
    assert sender.sent[0][:2] == (Channel.EMAIL, "asha@gmail.com")


def test_dev_mode_is_reported_but_the_code_is_never_returned(session, now):
    dev = FakeSender(dev_mode=True)
    svc = AuthService.for_session(session, sender=dev, secret=SECRET, clock=now, id_factory=lambda: UUID(int=0x6001), local_user_id=USER_A)
    result = svc.request_otp(Channel.PHONE, PHONE)
    assert result.dev_mode is True and dev.last_code not in repr(result)


def test_a_bad_identifier_is_refused_and_nothing_is_sent(service, sender):
    for channel, raw in ((Channel.PHONE, "12345"), (Channel.PHONE, "asha@gmail.com"), (Channel.EMAIL, "nope"), (Channel.EMAIL, E164)):
        with pytest.raises(AuthError) as err:
            service.request_otp(channel, raw)
        assert err.value.code == "invalid_identifier"
    assert sender.sent == []


def test_only_hashes_are_stored(service, sender, session):
    service.request_otp(Channel.PHONE, PHONE)
    row = session.scalars(select(OtpChallenge)).one()
    stored = " ".join(str(v) for v in (row.code_hash, row.identifier_hash, row.channel))
    assert sender.last_code not in stored and "9876543210" not in stored
    assert len(row.code_hash) == 64 and len(row.identifier_hash) == 64


def test_a_second_request_inside_a_minute_waits(service, sender, now):
    service.request_otp(Channel.PHONE, PHONE)
    now.advance(seconds=15)
    with pytest.raises(AuthError) as err:
        service.request_otp(Channel.PHONE, PHONE)
    assert err.value.code == "otp_rate_limited" and err.value.retry_after == 45
    assert len(sender.sent) == 1
    now.advance(seconds=46)
    service.request_otp(Channel.PHONE, PHONE)
    assert len(sender.sent) == 2


def test_the_limit_is_per_identifier(service, sender):
    service.request_otp(Channel.PHONE, PHONE)
    service.request_otp(Channel.PHONE, "9123456789")
    assert len(sender.sent) == 2


def test_five_codes_an_hour_then_the_sixth_waits_until_the_first_ages_out(service, sender, now):
    for _ in range(5):
        service.request_otp(Channel.PHONE, PHONE)
        now.advance(seconds=61)
    with pytest.raises(AuthError) as err:
        service.request_otp(Channel.PHONE, PHONE)
    assert err.value.code == "otp_rate_limited" and 3200 < err.value.retry_after < 3600
    assert len(sender.sent) == 5
    now.advance(seconds=err.value.retry_after)
    service.request_otp(Channel.PHONE, PHONE)
    assert len(sender.sent) == 6


def test_a_new_code_retires_the_old_one(service, sender, now):
    service.request_otp(Channel.PHONE, PHONE)
    first = sender.last_code
    now.advance(seconds=61)
    service.request_otp(Channel.PHONE, PHONE)
    if sender.last_code != first:  # a one in a million repeat would make the old code valid again
        with pytest.raises(AuthError):
            service.verify_otp(Channel.PHONE, PHONE, first)
    assert service.verify_otp(Channel.PHONE, PHONE, sender.last_code).account.phone == E164


@pytest.mark.parametrize("failure,code", [(OtpDeliveryError("delivery_failed", "x"), "otp_delivery_failed"),
                                          (OtpDeliveryError("channel_not_configured", "x"), "otp_channel_not_configured")])
def test_a_failed_delivery_is_reported_and_does_not_use_up_the_allowance(service, sender, session, failure, code):
    sender.fail_with = failure
    with pytest.raises(AuthError) as err:
        service.request_otp(Channel.PHONE, PHONE)
    assert err.value.code == code
    assert session.scalars(select(OtpChallenge)).all() == []
    sender.fail_with = None
    service.request_otp(Channel.PHONE, PHONE)  # no cooldown was charged
    assert len(sender.sent) == 1


def test_a_failed_delivery_leaves_an_earlier_valid_code_alone(service, sender, now):
    service.request_otp(Channel.PHONE, PHONE)
    code = sender.last_code
    now.advance(seconds=61)
    sender.fail_with = OtpDeliveryError("delivery_failed", "x")
    with pytest.raises(AuthError):
        service.request_otp(Channel.PHONE, PHONE)
    assert service.verify_otp(Channel.PHONE, PHONE, code).account.phone == E164


def test_old_challenges_are_purged_when_a_new_one_is_asked_for(service, sender, now, session):
    service.request_otp(Channel.PHONE, PHONE)
    now.advance(days=2)
    service.request_otp(Channel.PHONE, PHONE)
    assert len(session.scalars(select(OtpChallenge)).all()) == 1


# ---- checking a code -------------------------------------------------------------------------------------------------

def test_the_right_code_signs_in_once_and_stores_only_the_token_hash(service, sender, session):
    signed = sign_in(service, sender)
    assert len(signed.token) >= 40 and signed.account.phone == E164
    row = session.scalars(select(AuthSession)).one()
    assert signed.token not in row.token_hash and len(row.token_hash) == 64 and row.expires_at == signed.expires_at
    with pytest.raises(AuthError) as err:
        service.verify_otp(Channel.PHONE, PHONE, sender.last_code)  # the code is single use
    assert err.value.message == GENERIC


def test_every_failure_to_verify_reads_the_same(service, sender, now):
    messages = set()
    with pytest.raises(AuthError) as err:  # never asked for a code
        service.verify_otp(Channel.PHONE, PHONE, "123456")
    messages.add((err.value.code, err.value.message))
    service.request_otp(Channel.PHONE, PHONE)
    wrong = "000000" if sender.last_code != "000000" else "111111"
    for code in (wrong, "12ab", "", "1234567"):
        with pytest.raises(AuthError) as err:
            service.verify_otp(Channel.PHONE, PHONE, code)
        messages.add((err.value.code, err.value.message))
    now.advance(minutes=11)
    with pytest.raises(AuthError) as err:  # the right code, too late
        service.verify_otp(Channel.PHONE, PHONE, sender.last_code)
    messages.add((err.value.code, err.value.message))
    assert messages == {("otp_invalid", GENERIC)}


def test_five_wrong_codes_burn_the_challenge_even_for_the_right_code(service, sender):
    service.request_otp(Channel.PHONE, PHONE)
    right = sender.last_code
    wrong = "000000" if right != "000000" else "111111"
    for _ in range(5):
        with pytest.raises(AuthError):
            service.verify_otp(Channel.PHONE, PHONE, wrong)
    with pytest.raises(AuthError):
        service.verify_otp(Channel.PHONE, PHONE, right)


def test_a_code_for_one_identifier_does_not_work_for_another(service, sender):
    service.request_otp(Channel.PHONE, PHONE)
    with pytest.raises(AuthError):
        service.verify_otp(Channel.PHONE, "9123456789", sender.last_code)


def test_a_badly_formed_identifier_is_named_as_such(service):
    with pytest.raises(AuthError) as err:
        service.verify_otp(Channel.PHONE, "nope", "123456")
    assert err.value.code == "invalid_identifier"


# ---- accounts and the local ledger -----------------------------------------------------------------------------------

def test_the_first_account_claims_the_local_ledger_user(service, sender, session):
    signed = sign_in(service, sender)
    assert signed.account.id == USER_A and signed.is_new is True
    assert session.execute(text("select phone from users where id = :i"), {"i": USER_A.hex}).scalar() == E164


def test_a_later_different_account_gets_its_own_empty_user(service, sender):
    first = sign_in(service, sender)
    second = sign_in(service, sender, "asha@gmail.com", Channel.EMAIL)
    assert first.account.id == USER_A and second.account.id not in (USER_A, USER_B) and second.is_new is True
    assert service.account(USER_A).phone == E164 and service.account(USER_A).email is None


def test_signing_in_again_finds_the_same_account(service, sender, now):
    first = sign_in(service, sender)
    now.advance(minutes=5)
    again = sign_in(service, sender, "+91 98765 43210")
    assert again.account.id == first.account.id and again.is_new is False
    assert first.token != again.token


def test_onboarding_names_are_kept_for_a_new_account(service, sender):
    signed = sign_in(service, sender, display_name="  Asha K ", investor_label="Long-term")
    assert (signed.account.display_name, signed.account.investor_label, signed.account.needs_onboarding) == ("Asha K", "Long-term", False)


def test_an_account_without_a_name_needs_onboarding_and_a_named_one_is_not_renamed_by_sign_in(service, sender, now):
    first = sign_in(service, sender)
    assert first.account.needs_onboarding is True
    now.advance(minutes=5)
    named = sign_in(service, sender, display_name="Asha")
    assert named.account.display_name == "Asha"  # still unset, so the first name given is kept
    now.advance(minutes=5)
    again = sign_in(service, sender, display_name="Someone Else")
    assert again.account.display_name == "Asha"


def test_a_bad_name_is_refused_before_the_code_is_used_up(service, sender):
    service.request_otp(Channel.PHONE, PHONE)
    with pytest.raises(AuthError) as err:
        service.verify_otp(Channel.PHONE, PHONE, sender.last_code, display_name="x" * 41)
    assert err.value.code == "invalid_profile"
    assert service.verify_otp(Channel.PHONE, PHONE, sender.last_code).account.phone == E164  # the code still works


def test_the_masked_identifier_never_shows_the_whole_phone_or_email(service, sender):
    assert sign_in(service, sender).account.masked_identifier == "+91 ******3210"
    assert sign_in(service, sender, "asha.k@gmail.com", Channel.EMAIL).account.masked_identifier == "a***@gmail.com"


# ---- sessions --------------------------------------------------------------------------------------------------------

def test_a_token_resolves_to_its_user_until_it_expires(service, sender, now):
    signed = sign_in(service, sender)
    assert service.user_for_token(signed.token) == USER_A
    now.advance(days=29)
    assert service.user_for_token(signed.token) == USER_A
    now.advance(days=2)
    assert service.user_for_token(signed.token) is None


def test_garbage_and_empty_tokens_resolve_to_nobody(service):
    assert service.user_for_token("nonsense") is None
    assert service.user_for_token("") is None
    assert service.user_for_token(None) is None


def test_logout_ends_that_session_only_and_is_safe_to_repeat(service, sender, now):
    one = sign_in(service, sender)
    now.advance(minutes=5)
    two = sign_in(service, sender)
    service.logout(one.token)
    service.logout(one.token)
    service.logout("nonsense")
    service.logout(None)
    assert service.user_for_token(one.token) is None
    assert service.user_for_token(two.token) == USER_A


# ---- the profile -----------------------------------------------------------------------------------------------------

def test_a_profile_update_saves_and_returns_the_account(service, sender):
    sign_in(service, sender)
    acc = service.update_profile(USER_A, display_name="Asha K", investor_label="Index fan", avatar_initials="ak", theme_preference="light",
                                 reduced_motion=True, default_landing_view="/holdings")
    assert (acc.display_name, acc.investor_label, acc.avatar_initials, acc.theme_preference, acc.reduced_motion, acc.default_landing_view) == (
        "Asha K", "Index fan", "AK", "light", True, "/holdings")
    assert service.account(USER_A) == acc


def test_blank_text_clears_a_field_and_unmentioned_fields_stay(service, sender):
    sign_in(service, sender)
    service.update_profile(USER_A, display_name="Asha", investor_label="Label")
    acc = service.update_profile(USER_A, display_name="  ")
    assert acc.display_name is None and acc.investor_label == "Label"


@pytest.mark.parametrize("fields", [{"theme_preference": "neon"}, {"default_landing_view": "/admin"}, {"avatar_initials": "ABC"},
                                    {"avatar_initials": "A!"}, {"display_name": "x" * 41}, {"investor_label": "y" * 61}, {"reduced_motion": "yes"},
                                    {"phone": "+919999999999"}, {"email": "x@gmail.com"}, {"id": "1"}])
def test_a_bad_profile_value_is_refused_and_nothing_changes(service, sender, fields):
    sign_in(service, sender)
    before = service.account(USER_A)
    with pytest.raises(AuthError) as err:
        service.update_profile(USER_A, **fields)
    assert err.value.code == "invalid_profile"
    assert service.account(USER_A) == before


def test_one_users_profile_update_never_touches_another(service, sender):
    sign_in(service, sender)
    other = sign_in(service, sender, "asha@gmail.com", Channel.EMAIL)
    service.update_profile(other.account.id, display_name="Other")
    assert service.account(USER_A).display_name is None
    assert service.account(other.account.id).display_name == "Other"


def test_account_of_nobody_is_none(service):
    assert service.account(UUID(int=0xDEAD)) is None


def test_the_unrelated_local_user_row_is_untouched_by_other_sign_ins(service, sender, session):
    sign_in(service, sender, "asha@gmail.com", Channel.EMAIL)  # claims USER_A
    sign_in(service, sender)  # a different identity: a new user, USER_B stays an empty local row
    assert service.account(USER_B).phone is None and service.account(USER_B).email is None
