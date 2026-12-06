import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { errorBody, serveAuth, signedIn, signedOut } from "../test/authHandlers";
import { serve } from "../test/handlers";
import { renderApp } from "../test/render";
import { DEFAULT_PROFILE, getProfile, setProfile } from "./profile";

const SAVE_WAIT = { timeout: 3000 };

async function openApp(opts: Parameters<typeof serveAuth>[0] = {}, path = "/overview") {
  serve("full");
  const calls = serveAuth(opts);
  const view = renderApp(path);
  await screen.findByRole("heading", { level: 1, name: "Overview" });
  return { calls, ...view };
}

async function openPanel(opts: Parameters<typeof serveAuth>[0] = {}) {
  const ctx = await openApp(opts);
  await userEvent.click(await screen.findByRole("button", { name: /Investor|Asha/ }));
  return { ...ctx, panel: await screen.findByRole("dialog", { name: "Profile and preferences" }) };
}

describe("a signed-in account and this device's profile", () => {
  it("the account's saved choices are loaded once, without sending anything back", async () => {
    const { calls } = await openApp({ me: signedIn({ display_name: "Asha K", theme_preference: "light", reduced_motion: true, default_landing_view: "/overview" }) });
    await screen.findByRole("button", { name: /Asha K/ });
    await vi.waitFor(() => expect(document.documentElement.dataset.theme).toBe("light"));
    expect(getProfile()).toMatchObject({ name: "Asha K", theme: "light", reducedMotion: true });
    await new Promise((r) => setTimeout(r, 800)); // longer than the save delay
    expect(calls.patch).toHaveLength(0);
  });

  it("a change in the panel is saved after a short pause, as only the fields that changed", async () => {
    const { calls, panel } = await openPanel({ me: signedIn({ display_name: "Asha", investor_label: "Index investor" }) });
    const name = within(panel).getByLabelText("Display name");
    await userEvent.clear(name);
    await userEvent.type(name, "Asha Kulkarni");
    expect(calls.patch).toHaveLength(0); // still typing
    await vi.waitFor(() => expect(calls.patch).toHaveLength(1), SAVE_WAIT);
    expect(calls.patch[0]).toEqual({ display_name: "Asha Kulkarni" });
    expect(await within(panel).findByText("Saved to your account.")).toBeInTheDocument();
    expect(getProfile().name).toBe("Asha Kulkarni");
  });

  it("the header theme switch is saved to the account too", async () => {
    const { calls } = await openApp({ me: signedIn({ theme_preference: "dark" }) });
    await userEvent.click(await screen.findByRole("button", { name: "Switch to light theme" }));
    await vi.waitFor(() => expect(calls.patch).toEqual([{ theme_preference: "light" }]), SAVE_WAIT);
  });

  it("a failed save says so, and the change stays on this device", async () => {
    const { panel } = await openPanel({ me: signedIn({ display_name: "Asha" }), patch: () => HttpResponse.json({ detail: "boom" }, { status: 500 }) });
    await userEvent.type(within(panel).getByLabelText("Investor label"), "Long-term");
    expect(await within(panel).findByText("Could not save to your account. Your change is kept in this browser.", {}, SAVE_WAIT)).toBeInTheDocument();
    expect(getProfile().label).toBe("Index investorLong-term");
  });

  it("a refusal from the server is not retried in a loop", async () => {
    const { calls, panel } = await openPanel({ me: signedIn({ display_name: "Asha" }), patch: () => errorBody(422, "invalid_profile", "That profile value is not allowed.") });
    await userEvent.type(within(panel).getByLabelText("Investor label"), "x");
    await vi.waitFor(() => expect(calls.patch).toHaveLength(1), SAVE_WAIT);
    await new Promise((r) => setTimeout(r, 1200));
    expect(calls.patch).toHaveLength(1);
  });
});

describe("the account row in the profile panel", () => {
  it("signed out: says the profile stays on this device and offers sign-in; nothing is ever sent", async () => {
    const { calls, panel } = await openPanel();
    expect(within(panel).getByText(/Using Alterfolio on this device only/)).toBeInTheDocument();
    expect(within(panel).getByRole("link", { name: "Sign in with a code" })).toHaveAttribute("href", "/login");
    expect(within(panel).getByText("Preferences live in this browser only. Nothing on this panel is sent to the server.")).toBeInTheDocument();
    await userEvent.type(within(panel).getByLabelText("Display name"), "Local");
    await new Promise((r) => setTimeout(r, 800));
    expect(calls.patch).toHaveLength(0);
  });

  it("signed in: shows the masked identifier only, and the note about where the profile is kept changes", async () => {
    const { panel } = await openPanel({ me: signedIn({ masked_identifier: "+91 ******3210" }) });
    expect(within(panel).getByText(/Signed in as/)).toHaveTextContent("Signed in as +91 ******3210");
    expect(within(panel).getByText(/saved to your account on this server and kept in this browser/i)).toBeInTheDocument();
    expect(within(panel).queryByText(/Nothing on this panel is sent to the server/)).toBeNull();
    expect(document.body.textContent).not.toMatch(/9876543210/);
  });

  it("Sign out ends the session, clears the profile from this device and returns to the landing page", async () => {
    const { calls, router, panel } = await openPanel({ me: signedIn({ display_name: "Asha K", theme_preference: "light" }) });
    await userEvent.click(within(panel).getByRole("button", { name: "Sign out" }));
    await screen.findByRole("heading", { level: 1, name: /See what your trades really left you with/ });
    expect(calls.logout).toBe(1);
    expect(router.state.location.pathname).toBe("/");
    expect(getProfile()).toEqual(DEFAULT_PROFILE);
    expect(window.localStorage.getItem("alterfolio.profile")).not.toMatch(/Asha/);
  });

  it("a sign-out that cannot reach the server says so and keeps the account", async () => {
    const { calls, panel } = await openPanel({ me: signedIn({ display_name: "Asha K" }) });
    const { server } = await import("../test/server");
    const { http } = await import("msw");
    server.use(http.post("*/api/auth/logout", () => HttpResponse.error()));
    await userEvent.click(within(panel).getByRole("button", { name: "Sign out" }));
    expect(await within(panel).findByRole("alert")).toHaveTextContent("Could not sign out. Check the connection and try again.");
    expect(calls.logout).toBe(0);
    expect(getProfile().name).toBe("Asha K");
  });
});

describe("when an account is required", () => {
  it("a signed-out visitor to any app screen is sent to sign in", async () => {
    serve("full");
    serveAuth({ me: { ...signedOut, auth_required: true } });
    const { router } = renderApp("/holdings");
    await vi.waitFor(() => expect(router.state.location.pathname).toBe("/login"));
  });

  it("a signed-in user is not", async () => {
    serve("full");
    serveAuth({ me: signedIn({}, true) });
    const { router } = renderApp("/holdings");
    await screen.findByRole("heading", { level: 1, name: /Holdings/ });
    expect(router.state.location.pathname).toBe("/holdings");
  });
});

describe("local preferences are untouched without an account", () => {
  it("a profile set before this feature still loads and applies", async () => {
    setProfile({ name: "Local Lee", theme: "light" });
    await openApp();
    await screen.findByRole("button", { name: /Local Lee/ });
    await vi.waitFor(() => expect(document.documentElement.dataset.theme).toBe("light"));
  });
});
