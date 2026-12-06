import { act, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { HttpResponse } from "msw";
import { afterEach, describe, expect, it, vi } from "vitest";

import { getProfile, setProfile } from "../../app/profile";
import { ACCOUNT, errorBody, serveAuth, signedIn, WRONG_CODE } from "../../test/authHandlers";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";

afterEach(() => vi.useRealTimers());

async function open(opts: Parameters<typeof serveAuth>[0] = {}) {
  serve("full");
  const calls = serveAuth(opts);
  const view = renderApp("/login");
  await screen.findByRole("heading", { level: 1, name: "Sign in to Alterfolio" });
  return { calls, ...view };
}

const phoneField = () => screen.getByLabelText("Mobile number");
const sendOtp = () => userEvent.click(screen.getByRole("button", { name: "Send OTP" }));
const codeCells = () => screen.getAllByLabelText(/^Digit \d of 6$/) as HTMLInputElement[];

async function toCodeStep(opts: Parameters<typeof serveAuth>[0] = {}, phone = "9876543210") {
  const ctx = await open(opts);
  await userEvent.type(phoneField(), phone);
  await sendOtp();
  await screen.findByRole("heading", { name: "Enter your code" });
  return ctx;
}

describe("step 1: where to send the code", () => {
  it("starts on Phone with the +91 prefix, and says sign-in is optional", async () => {
    await open();
    const channels = screen.getByRole("radiogroup", { name: "Sign in with" });
    expect(within(channels).getByRole("radio", { name: "Phone" })).toBeChecked();
    expect(screen.getByText("+91")).toBeInTheDocument();
    expect(phoneField()).toHaveAttribute("inputmode", "numeric");
    expect(screen.getByText(/Signing in is optional/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Continue without signing in" })).toHaveAttribute("href", "/overview");
  });

  it("the Gmail choice swaps the field and clears an earlier complaint", async () => {
    await open();
    await userEvent.click(screen.getByRole("button", { name: "Send OTP" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Enter a 10-digit Indian mobile number");
    await userEvent.click(screen.getByRole("radio", { name: "Gmail" }));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByLabelText("Mobile number")).toBeNull();
    expect(screen.getByLabelText("Gmail address")).toHaveAttribute("type", "email");
  });

  it("a number that cannot be a mobile is explained and nothing is sent", async () => {
    const { calls } = await open();
    await userEvent.type(phoneField(), "12345");
    await sendOtp();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Enter a 10-digit Indian mobile number that starts with 6, 7, 8 or 9.");
    expect(phoneField()).toHaveAttribute("aria-invalid", "true");
    expect(phoneField()).toHaveAccessibleDescription(alert.textContent ?? "");
    expect(calls.request).toHaveLength(0);
  });

  it("sends +91 and the ten digits, then moves to the code step with the masked number", async () => {
    const { calls } = await toCodeStep({}, " 98765-43210 ");
    expect(calls.request).toEqual([{ channel: "phone", identifier: "+919876543210" }]);
    expect(screen.getByText(/\+91 \*{6}3210/)).toBeInTheDocument();
    expect(screen.queryByText(/Development mode/)).toBeNull();
  });

  it("a Gmail address is sent trimmed and lower-case", async () => {
    const { calls } = await open();
    await userEvent.click(screen.getByRole("radio", { name: "Gmail" }));
    await userEvent.type(screen.getByLabelText("Gmail address"), "  Asha.K@Gmail.com ");
    await sendOtp();
    await screen.findByRole("heading", { name: "Enter your code" });
    expect(calls.request).toEqual([{ channel: "email", identifier: "asha.k@gmail.com" }]);
    expect(screen.getByText(/a\*\*\*@gmail\.com/)).toBeInTheDocument();
  });

  it("a server refusal (too many requests) is shown in the server's own words and stays on step 1", async () => {
    await open({ request: () => errorBody(429, "otp_rate_limited", "Wait 40 seconds before asking for another code.", { retry_after: 40 }) });
    await userEvent.type(phoneField(), "9876543210");
    await sendOtp();
    expect(await screen.findByRole("alert")).toHaveTextContent("Wait 40 seconds before asking for another code.");
    expect(screen.queryByRole("heading", { name: "Enter your code" })).toBeNull();
    expect(screen.getByRole("button", { name: "Send OTP" })).toBeEnabled();
  });

  it("a channel the server cannot deliver on says so", async () => {
    await open({ request: () => errorBody(503, "otp_channel_not_configured", "Sign-in codes by text message are not set up on this server.") });
    await userEvent.type(phoneField(), "9876543210");
    await sendOtp();
    expect(await screen.findByRole("alert")).toHaveTextContent("not set up on this server");
  });

  it("an unreachable server is reported without losing what was typed", async () => {
    await open({ request: () => HttpResponse.error() });
    await userEvent.type(phoneField(), "9876543210");
    await sendOtp();
    expect(await screen.findByRole("alert")).toHaveTextContent("The server did not answer.");
    expect(phoneField()).toHaveValue("9876543210");
  });
});

describe("step 2: the code", () => {
  it("in local mode the screen says where the code went and never shows it", async () => {
    await toCodeStep({ dev: true });
    expect(screen.getByRole("status")).toHaveTextContent(/Development mode: no message was sent\. Your code is in the window where the backend runs\./);
    expect(document.body.textContent).not.toMatch(/\b\d{6}\b/);
  });

  it("Verify & Continue waits for all six digits and posts them with the same identifier", async () => {
    const { calls, router } = await toCodeStep();
    const verify = screen.getByRole("button", { name: "Verify & Continue" });
    expect(verify).toBeDisabled();
    await userEvent.type(codeCells()[0]!, "48291");
    expect(verify).toBeDisabled();
    await userEvent.keyboard("3");
    expect(verify).toBeEnabled();
    await userEvent.click(verify);
    await vi.waitFor(() => expect(router.state.location.pathname).toBe("/overview"));
    expect(calls.verify).toEqual([{ channel: "phone", identifier: "+919876543210", code: "482913" }]);
  });

  it("a pasted code can be submitted straight away with Enter", async () => {
    const { calls, router } = await toCodeStep();
    await userEvent.click(codeCells()[0]!);
    await userEvent.paste("738 201");
    await userEvent.keyboard("{Enter}");
    await vi.waitFor(() => expect(router.state.location.pathname).toBe("/overview"));
    expect(calls.verify[0]).toMatchObject({ code: "738201" });
  });

  it("a wrong code is explained, the fields empty and the cursor returns to the first", async () => {
    const { router } = await toCodeStep({ verify: () => errorBody(401, "otp_invalid", WRONG_CODE) });
    await userEvent.click(codeCells()[0]!);
    await userEvent.paste("111111");
    await userEvent.click(screen.getByRole("button", { name: "Verify & Continue" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(WRONG_CODE);
    expect(codeCells().every((c) => c.value === "")).toBe(true);
    await vi.waitFor(() => expect(codeCells()[0]).toHaveFocus());
    expect(router.state.location.pathname).toBe("/login");
  });

  it("goes to the view the account chose, and keeps that account's preferences on this device", async () => {
    const { router } = await toCodeStep({ signedInAs: { account: { ...ACCOUNT, theme_preference: "light", default_landing_view: "/holdings", display_name: "Asha K", reduced_motion: true }, is_new: false } });
    await userEvent.click(codeCells()[0]!);
    await userEvent.paste("123456");
    await userEvent.click(screen.getByRole("button", { name: "Verify & Continue" }));
    await vi.waitFor(() => expect(router.state.location.pathname).toBe("/holdings"));
    expect(getProfile()).toMatchObject({ name: "Asha K", theme: "light", reducedMotion: true, landing: "/holdings" });
  });

  it("Change number returns to step 1 with what was typed", async () => {
    await toCodeStep();
    await userEvent.click(screen.getByRole("button", { name: /Change (number|address)/ }));
    expect(phoneField()).toHaveValue("9876543210");
    expect(screen.queryByRole("heading", { name: "Enter your code" })).toBeNull();
  });
});

describe("resending", () => {
  it("counts down from the server's wait, then offers a new code and starts the wait again", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    const { calls } = await toCodeStep();
    const resend = () => screen.getByRole("button", { name: /Resend code/ });
    expect(resend()).toBeDisabled();
    expect(resend()).toHaveTextContent("Resend code in 60 s");
    act(() => vi.advanceTimersByTime(25_000));
    expect(resend()).toHaveTextContent("Resend code in 35 s");
    act(() => vi.advanceTimersByTime(35_000));
    expect(resend()).toBeEnabled();
    expect(resend()).toHaveTextContent(/^Resend code$/);
    await userEvent.setup({ advanceTimers: vi.advanceTimersByTime }).click(resend());
    await vi.waitFor(() => expect(calls.request).toHaveLength(2));
    await vi.waitFor(() => expect(resend()).toBeDisabled());
    expect(resend()).toHaveTextContent("Resend code in 60 s");
    expect(screen.getByRole("status")).toHaveTextContent("A new code was sent.");
  });

  it("a refusal on resend shows the server's words and uses the server's wait", async () => {
    let n = 0;
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] }); // before the code step, so its countdown runs on the fake clock
    await toCodeStep({ request: () => (++n > 1 ? errorBody(429, "otp_rate_limited", "Too many codes were requested. Try again in 49 minutes.", { retry_after: 2900 }) : undefined) });
    act(() => vi.advanceTimersByTime(60_000));
    await userEvent.setup({ advanceTimers: vi.advanceTimersByTime }).click(screen.getByRole("button", { name: /Resend code/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Try again in 49 minutes.");
    expect(screen.getByRole("button", { name: /Resend code/ })).toBeDisabled();
  });
});

describe("first sign-in", () => {
  const brandNew = { account: { ...ACCOUNT, display_name: null, investor_label: null, needs_onboarding: true }, is_new: true };

  async function verified(local?: Parameters<typeof setProfile>[0]) {
    if (local) setProfile(local);
    const ctx = await toCodeStep({ signedInAs: brandNew });
    await userEvent.click(codeCells()[0]!);
    await userEvent.paste("123456");
    await userEvent.click(screen.getByRole("button", { name: "Verify & Continue" }));
    return ctx;
  }

  it("a new account is asked for a name and a label, both optional", async () => {
    const { router } = await verified();
    await screen.findByRole("heading", { name: "Welcome. Who is this for?" });
    expect(screen.getByLabelText("Display name")).toBeInTheDocument();
    expect(screen.getByLabelText("Investor label")).toBeInTheDocument();
    expect(router.state.location.pathname).toBe("/login"); // still here until they choose
  });

  it("Save and continue stores both on the account and on this device, then opens the app", async () => {
    const { calls, router } = await verified();
    await userEvent.type(await screen.findByLabelText("Display name"), "Asha K");
    await userEvent.type(screen.getByLabelText("Investor label"), "Index investor");
    await userEvent.click(screen.getByRole("button", { name: "Save and continue" }));
    await vi.waitFor(() => expect(router.state.location.pathname).toBe("/overview"));
    expect(calls.patch.at(-1)).toMatchObject({ display_name: "Asha K", investor_label: "Index investor" });
    expect(getProfile()).toMatchObject({ name: "Asha K", label: "Index investor" });
  });

  it("Skip for now sends nothing more and opens the app", async () => {
    const { calls, router } = await verified();
    await userEvent.click(await screen.findByRole("button", { name: "Skip for now" }));
    await vi.waitFor(() => expect(router.state.location.pathname).toBe("/overview"));
    expect(calls.patch.filter((p) => "display_name" in p && p.display_name !== null)).toHaveLength(0);
  });

  it("choices made on this device before signing in carry over to the new account", async () => {
    const { calls } = await verified({ theme: "light", reducedMotion: true, landing: "/sources" });
    await screen.findByRole("heading", { name: "Welcome. Who is this for?" });
    expect(calls.patch[0]).toMatchObject({ theme_preference: "light", reduced_motion: true, default_landing_view: "/sources" });
  });

  it("an existing account skips the welcome step", async () => {
    const { router } = await toCodeStep();
    await userEvent.click(codeCells()[0]!);
    await userEvent.paste("123456");
    await userEvent.click(screen.getByRole("button", { name: "Verify & Continue" }));
    await vi.waitFor(() => expect(router.state.location.pathname).toBe("/overview"));
    expect(screen.queryByRole("heading", { name: /Welcome/ })).toBeNull();
  });
});

describe("already signed in", () => {
  it("visiting /login goes straight to the account's chosen view", async () => {
    serve("full");
    serveAuth({ me: signedIn({ default_landing_view: "/holdings" }) });
    const { router } = renderApp("/login");
    await vi.waitFor(() => expect(router.state.location.pathname).toBe("/holdings"));
  });
});
