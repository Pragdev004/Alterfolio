# Landing page, OTP sign-in and stored accounts (design)

Status: decisions confirmed by the owner 2026-12-04. Not committed. Dashboard design, navigation and naming stay as they were
(the Alterview rename was undone; the clarity extras NextStep, hints and list-first Holdings were kept).

## Owner decisions
- Sign-in is **optional**. Signed out, the app works exactly as today as the single local user. The **first account to sign in is linked
  to the existing local ledger user**, so nothing is lost. Later accounts get their own empty ledgers.
- `/` shows the **landing page to signed-out visitors** and sends signed-in users to their chosen view. "Explore Dashboard" opens the
  app in local mode.
- OTP delivery starts in **local dev mode** (code printed in the server log, dev banner in the UI). Gmail SMTP and Twilio SMS adapters
  are built behind a sender and tested with fakes; they are not run live until credentials are added to `backend/.env`.

## Backend
- Migration `0007`: `users` gains `phone` (unique, nullable), `email` (unique, nullable, lower case), `display_name`, `investor_label`,
  `avatar_initials`, `theme_preference`, `reduced_motion`, `default_landing_view`, `last_login_at`; new tables `otp_challenges`
  (hashed code, 10 minute expiry, attempts, consumed) and `auth_sessions` (hashed token, expiry, revoked). No PAN, no CAS password, no
  plaintext OTP or token is ever stored.
- OTP: 6 digits from `secrets`, stored as HMAC-SHA256(server secret, challenge id + code). 5 attempts per challenge, 60 s cooldown between
  sends, 5 sends per identifier per hour. A new challenge retires the older ones. Unknown and wrong codes get the same answer.
- Session: random 32-byte token, only its SHA-256 is stored; cookie `alterfolio_session`, `HttpOnly`, `SameSite=Lax`, `Secure` when
  configured, 30 days. `get_current_user_id` returns the session's user, else the local user (signed-out behaviour unchanged).
- Routes under `/api/auth`: `POST otp/request`, `POST otp/verify`, `GET me`, `PATCH profile`, `POST logout`.
- Boundaries: delivery adapters live in `providers/otp/` (stdlib only: `smtplib`, `urllib`), the `OtpSender` protocol is defined in
  `services/auth.py` (adapters satisfy it structurally), concrete adapters are chosen in `api/main.py`. No boundary test is edited.
- Settings: `ALTERFOLIO_OTP_PROVIDER` (`console` default or `live`), `ALTERFOLIO_AUTH_SECRET`, `ALTERFOLIO_AUTH_COOKIE_SECURE`,
  `ALTERFOLIO_SMTP_*`, `ALTERFOLIO_TWILIO_*`. No secret is hardcoded; `.env.example` lists the names only.

## Frontend
- Public routes outside the app shell: `/` (landing for visitors, redirect for signed-in) and `/login`. The app routes are unchanged.
- Landing: system serif hero, plain explanation of the four things the app does, a synthetic product preview (clearly labelled sample data),
  CTAs "Sign in with OTP" and "Explore Dashboard". No external fonts or requests.
- Login: channel toggle (Phone, Gmail), identifier input with +91 validation, Send OTP with cooldown and resend, six-digit input with
  auto-advance and paste, optional first-time name and label, dev banner in console mode, fixed error wording.
- Profile sync: when signed in, the server record is the source of truth for the profile panel; changes are saved with `PATCH`. The
  Profile panel shows the masked identifier and a Sign out button.

## Out of scope
Passwords, social login, account deletion, SMS cost handling, live Gmail or Twilio verification, `holdout.jsonl`, `schema.d.ts`, commits.
