from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from app.api.deps import SESSION_COOKIE, get_auth_service, get_session
from app.domain.auth import SESSION_TTL
from app.schemas.auth import AccountOut, MeOut, OtpRequestedOut, OtpRequestIn, OtpVerifyIn, ProfilePatchIn, SignedInOut
from app.services.auth import Account, AuthError, AuthService

router = APIRouter(prefix="/api/auth", tags=["auth"])

_STATUS = {
    "invalid_identifier": 422, "invalid_profile": 422, "otp_rate_limited": 429, "otp_invalid": 401, "not_signed_in": 401,
    "otp_delivery_failed": 502, "otp_channel_not_configured": 503,
}


async def auth_error(_: Request, exc: AuthError) -> JSONResponse:
    detail: dict[str, object] = {"code": exc.code, "message": exc.message}
    headers = {}
    if exc.retry_after is not None:
        detail["retry_after"] = exc.retry_after
        headers["Retry-After"] = str(exc.retry_after)
    return JSONResponse(status_code=_STATUS.get(exc.code, 400), content={"detail": detail}, headers=headers)


def present_account(account: Account) -> AccountOut:
    channel = "phone" if account.phone else "email" if account.email else None
    return AccountOut(
        id=account.id, channel=channel, masked_identifier=account.masked_identifier, display_name=account.display_name,
        investor_label=account.investor_label, avatar_initials=account.avatar_initials, theme_preference=account.theme_preference,
        reduced_motion=account.reduced_motion, default_landing_view=account.default_landing_view, needs_onboarding=account.needs_onboarding,
    )


@router.post("/otp/request", response_model=OtpRequestedOut)
def request_otp(body: OtpRequestIn, service: AuthService = Depends(get_auth_service), session=Depends(get_session)):
    result = service.request_otp(body.channel, body.identifier)
    session.commit()
    return OtpRequestedOut(channel=result.channel, masked=result.masked, expires_in_seconds=result.expires_in_seconds,
                           resend_after_seconds=result.resend_after_seconds, dev_mode=result.dev_mode)


@router.post("/otp/verify", response_model=SignedInOut)
def verify_otp(body: OtpVerifyIn, request: Request, response: Response, service: AuthService = Depends(get_auth_service), session=Depends(get_session)):
    try:
        signed = service.verify_otp(body.channel, body.identifier, body.code, display_name=body.display_name, investor_label=body.investor_label)
    except AuthError:
        session.commit()  # a wrong code still counts as an attempt
        raise
    session.commit()
    response.set_cookie(SESSION_COOKIE, signed.token, max_age=SESSION_TTL.days * 86400, httponly=True, samesite="lax", path="/",
                        secure=request.app.state.settings.auth_cookie_secure)
    return SignedInOut(account=present_account(signed.account), is_new=signed.is_new)


@router.get("/me", response_model=MeOut)
def me(request: Request, service: AuthService = Depends(get_auth_service)):
    """Signed out is a normal answer (200, account null), not an error: the landing page asks on every visit."""
    user_id = service.user_for_token(request.cookies.get(SESSION_COOKIE))
    account = service.account(user_id) if user_id is not None else None
    return MeOut(signed_in=account is not None, auth_required=request.app.state.settings.auth_required,
                 account=present_account(account) if account is not None else None)


@router.patch("/profile", response_model=AccountOut)
def update_profile(body: ProfilePatchIn, request: Request, service: AuthService = Depends(get_auth_service), session=Depends(get_session)):
    user_id = service.user_for_token(request.cookies.get(SESSION_COOKIE))
    if user_id is None:
        raise AuthError("not_signed_in", "Sign in to change your profile.")
    account = service.update_profile(user_id, **body.model_dump(exclude_unset=True))
    session.commit()
    return present_account(account)


@router.post("/logout", status_code=204)
def logout(request: Request, service: AuthService = Depends(get_auth_service), session=Depends(get_session)):
    service.logout(request.cookies.get(SESSION_COOKIE))
    session.commit()
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="lax", secure=request.app.state.settings.auth_cookie_secure)
    return response
