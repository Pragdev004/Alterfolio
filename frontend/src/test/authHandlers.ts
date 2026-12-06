import { http, HttpResponse } from "msw";

import type { Account, MeOut, OtpRequestedOut, SignedInOut } from "../shared/api/auth";
import { server } from "./server";

export const ACCOUNT: Account = {
  id: "00000000-0000-0000-0000-00000000000a", channel: "phone", masked_identifier: "+91 ******3210", display_name: "Asha K",
  investor_label: "Index investor", avatar_initials: null, theme_preference: "dark", reduced_motion: false, default_landing_view: "/overview",
  needs_onboarding: false,
};
export const signedOut: MeOut = { signed_in: false, auth_required: false, account: null };
export const signedIn = (over: Partial<Account> = {}, authRequired = false): MeOut => ({ signed_in: true, auth_required: authRequired, account: { ...ACCOUNT, ...over } });

interface Options {
  me?: MeOut;
  dev?: boolean;
  /** What a successful verify returns; default is the existing account, not new. */
  signedInAs?: SignedInOut;
  /** Replace a reply to force a server error. */
  request?: (body: { channel: string; identifier: string }) => Response | undefined;
  verify?: (body: Record<string, unknown>) => Response | undefined;
  patch?: (body: Record<string, unknown>) => Response | undefined;
}

export interface Calls {
  request: { channel: string; identifier: string }[];
  verify: Record<string, unknown>[];
  patch: Record<string, unknown>[];
  logout: number;
}

export const errorBody = (status: number, code: string, message: string, extra: Record<string, unknown> = {}) =>
  HttpResponse.json({ detail: { code, message, ...extra } }, { status });
export const WRONG_CODE = "That code is not valid or has expired. Ask for a new one.";

/** A tiny stateful stand-in for /api/auth: sign-in flips what /me answers, a PATCH changes the account, logout signs out. */
export function serveAuth(opts: Options = {}): Calls {
  const calls: Calls = { request: [], verify: [], patch: [], logout: 0 };
  let me = opts.me ?? signedOut;
  server.use(
    http.get("*/api/auth/me", () => HttpResponse.json(me)),
    http.post("*/api/auth/otp/request", async ({ request }) => {
      const body = (await request.json()) as { channel: string; identifier: string };
      calls.request.push(body);
      const forced = opts.request?.(body);
      if (forced) return forced;
      const out: OtpRequestedOut = {
        channel: body.channel as "phone" | "email", masked: body.channel === "phone" ? "+91 ******3210" : "a***@gmail.com",
        expires_in_seconds: 600, resend_after_seconds: 60, dev_mode: opts.dev ?? false,
      };
      return HttpResponse.json(out);
    }),
    http.post("*/api/auth/otp/verify", async ({ request }) => {
      const body = (await request.json()) as Record<string, unknown>;
      calls.verify.push(body);
      const forced = opts.verify?.(body);
      if (forced) return forced;
      const out = opts.signedInAs ?? { account: ACCOUNT, is_new: false };
      me = { signed_in: true, auth_required: me.auth_required, account: out.account };
      return HttpResponse.json(out);
    }),
    http.patch("*/api/auth/profile", async ({ request }) => {
      const body = (await request.json()) as Record<string, unknown>;
      calls.patch.push(body);
      const forced = opts.patch?.(body);
      if (forced) return forced;
      const account = { ...(me.account ?? ACCOUNT), ...body, needs_onboarding: ((body.display_name as string | null | undefined) ?? me.account?.display_name ?? null) === null } as Account;
      me = { ...me, signed_in: true, account };
      return HttpResponse.json(account);
    }),
    http.post("*/api/auth/logout", () => {
      calls.logout += 1;
      me = { ...me, signed_in: false, account: null };
      return new HttpResponse(null, { status: 204 });
    }),
  );
  return calls;
}
