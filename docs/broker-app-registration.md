# Registering Alterfolio's own broker app (one time, free)

Users of the broker connect flow never type a key. They click Connect, then log in on the broker's own page. That works because
Alterfolio is registered as an app with each broker once, and this server holds the app's key and secret in `backend/.env`
(git-ignored; never commit it). This page is the one-time setup. Status 2026-12-04: written from public broker pages, not yet
walked through with a live account; check each broker's current terms before relying on it.

## What "free" and "multi-user" mean here
- Registering an app costs nothing at Zerodha (personal app), Upstox, Fyers, Dhan or Angel One.
- A **personal** app lets only its owner log in. Letting other people log in through your app is called multi-user access. Every
  broker below gates it behind an approval, not a fee. Until it is granted, the connect flow works for your own account only.
- Multi-user also means a server that holds the app secret and each user's login. That is a hosting and compliance step beyond
  this local app, so treat it as a later decision.

## Zerodha (Kite Connect)
1. Sign in at developers.kite.trade and create an app. Redirect URL: `http://127.0.0.1:8000/brokers/zerodha/callback`
   (change the host and port if you set `ALTERFOLIO_PUBLIC_BASE_URL`).
2. Put the key and secret in `backend/.env`:
   `ALTERFOLIO_ZERODHA_API_KEY=...` and `ALTERFOLIO_ZERODHA_API_SECRET=...`, then restart the backend.
3. Multi-user: write to kiteconnect@zerodha.com with the product details; their compliance team decides.
4. Limit: Kite returns only today's trades. Older trades come from the Console tradebook file.

## Others (adapters not built yet)
- **Upstox:** a developer app gives OAuth for your own account; a multi-client app is created by the Upstox team on request.
- **Fyers:** a third-party app (any Fyers client can log in) is created by contacting Fyers; redirect URL must be an address you control.
- **Dhan:** partner access (partner id and secret) comes from Dhan on request.
- **Angel One:** SmartAPI Publisher Login is self-serve and free; trade history is day-only.
- **Groww:** no OAuth. The user makes a token in Groww settings and pastes it; it expires daily at 6 AM.

## Draft request for multi-user access (edit before sending)
> Subject: Multi-user read-only access for a personal-portfolio app
> I am building Alterfolio, a local-first portfolio and trade-review tool for individual NSE/BSE investors. I would like users to
> log in with their own broker account and let the app READ their executed trades and holdings. The app never places or changes
> orders and stores no password. Tokens are kept in server memory only. Could you tell me the process, terms and any approval needed
> for multi-user read-only access, and whether it carries a fee?

## Why PAN cannot find your brokers
No public service returns the brokers linked to a PAN. The NSDL/CDSL consolidated statement (CAS), which you request yourself,
lists your demat accounts; Alterfolio already imports it. Alterfolio keeps only the masked PAN.
