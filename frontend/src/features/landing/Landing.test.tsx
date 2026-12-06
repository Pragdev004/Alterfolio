import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";

import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { delay, http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { setProfile } from "../../app/profile";
import { serveAuth, signedIn } from "../../test/authHandlers";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const root = process.cwd();
const landingText = () => document.querySelector("main")?.textContent ?? "";

async function visit(opts: Parameters<typeof serveAuth>[0] = {}) {
  serve("full");
  serveAuth(opts);
  const view = renderApp("/");
  await screen.findByRole("heading", { level: 1, name: /See what your trades really left you with/ });
  return view;
}

describe("who sees the landing page", () => {
  it("a visitor who is not signed in sees it at /, and stays there", async () => {
    const { router } = await visit();
    expect(router.state.location.pathname).toBe("/");
    expect(document.title).toBe("Alterfolio: what your trades really left you with");
  });

  it("a signed-in user goes straight to the view they chose", async () => {
    serve("full");
    serveAuth({ me: signedIn({ default_landing_view: "/holdings" }) });
    const { router } = renderApp("/");
    await vi.waitFor(() => expect(router.state.location.pathname).toBe("/holdings"));
    expect(screen.queryByRole("heading", { level: 1, name: /See what your trades really left you with/ })).toBeNull();
  });

  it("nothing flashes while the server is still being asked", async () => {
    serve("full");
    serveAuth();
    server.use(http.get("*/api/auth/me", async () => { await delay(150); return HttpResponse.json({ signed_in: false, auth_required: false, account: null }); }));
    renderApp("/");
    expect(screen.queryByRole("heading", { level: 1 })).toBeNull();
    expect(await screen.findByRole("heading", { level: 1, name: /See what your trades really left you with/ })).toBeInTheDocument();
  });

  it("an unreachable server still shows the page", async () => {
    serve("full");
    server.use(http.get("*/api/auth/me", () => HttpResponse.error()));
    renderApp("/");
    expect(await screen.findByRole("heading", { level: 1, name: /See what your trades really left you with/ })).toBeInTheDocument();
  });

  it("when the server requires an account, the app sends a signed-out visitor to sign in", async () => {
    serve("full");
    serveAuth({ me: { signed_in: false, auth_required: true, account: null } });
    const { router } = renderApp("/overview");
    await vi.waitFor(() => expect(router.state.location.pathname).toBe("/login"));
  });
});

describe("the two ways in", () => {
  it("Sign in with OTP opens the sign-in screen, and Explore Dashboard opens the app", async () => {
    await visit();
    const signIn = screen.getAllByRole("link", { name: "Sign in with OTP" });
    const explore = screen.getAllByRole("link", { name: "Explore Dashboard" });
    expect(signIn.length).toBeGreaterThanOrEqual(2); // top bar and hero, again at the end
    expect(explore.length).toBeGreaterThanOrEqual(2);
    for (const a of signIn) expect(a).toHaveAttribute("href", "/login");
    for (const a of explore) expect(a).toHaveAttribute("href", "/overview");
  });

  it("Explore Dashboard opens the view this device chose to start on", async () => {
    setProfile({ landing: "/sources" });
    await visit();
    for (const a of screen.getAllByRole("link", { name: "Explore Dashboard" })) expect(a).toHaveAttribute("href", "/sources");
  });

  it("following Explore Dashboard lands in the app with no account", async () => {
    const { router } = await visit();
    await userEvent.click(screen.getAllByRole("link", { name: "Explore Dashboard" })[0]!);
    await screen.findByRole("heading", { level: 1, name: "Overview" });
    expect(router.state.location.pathname).toBe("/overview");
  });
});

describe("what the page says", () => {
  it("explains the four things in plain English, each under its own heading", async () => {
    await visit();
    const headings = screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent);
    expect(headings).toEqual(expect.arrayContaining(["Profit after every charge", "The habits behind your results", "Skill or luck", "Statements that reconcile", "A Copilot that cites its numbers"]));
    const text = landingText();
    expect(text).toMatch(/Securities transaction tax, exchange fees, GST, stamp duty/);
    expect(text).toMatch(/Splits and bonuses you confirm adjust your quantities/);
    expect(text).toMatch(/CAMS, KFintech, NSDL or CDSL/);
    expect(text).toMatch(/masked PAN, such as XXXXX1234E/);
    expect(text).toMatch(/password opens the file once and is never kept/);
    expect(text).toMatch(/a check rejects any number that is not among them/);
  });

  it("makes no promise of advice, returns or live data", async () => {
    await visit();
    const text = landingText();
    expect(text).not.toMatch(/\b(buy|sell|should|recommend|guarantee|outperform)\b/i);
    expect(text).not.toMatch(/\b(live|real-?time|right now|up to the minute)\b/i);
    expect(text).not.toMatch(/\d+(\.\d+)?\s?% (returns?|gains?|profit)/i);
    expect(screen.getByRole("contentinfo")).toHaveTextContent("Educational, not financial advice.");
  });

  it("has one h1, the usual landmarks and a skip link", async () => {
    await visit();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Skip to content" })).toHaveAttribute("href", "#main");
  });

  it("has a theme switch", async () => {
    await visit();
    await userEvent.click(screen.getByRole("button", { name: "Switch to light theme" }));
    expect(document.documentElement.dataset.theme).toBe("light");
  });
});

describe("the sample preview", () => {
  const preview = () => screen.getByRole("region", { name: "Sample data preview" });

  it("says it is made up, and shows no figure from anyone's ledger", async () => {
    await visit(); // any request for real data would fail the test: only /api/auth/me is served
    expect(within(preview()).getByText("Sample data")).toBeInTheDocument();
    expect(within(preview()).getByText(/Made-up numbers for a made-up investor/)).toBeInTheDocument();
  });

  it("starts on the net result, and taking off charges shows each charge and the profit that remains", async () => {
    await visit();
    const p = within(preview());
    expect(p.getByRole("radio", { name: "Net result" })).toBeChecked();
    expect(p.getByText("Profit before charges")).toBeInTheDocument();
    expect(p.queryByText("Securities transaction tax")).toBeNull();
    await userEvent.click(p.getByRole("checkbox", { name: "Take off charges" }));
    expect(p.getByText("Securities transaction tax")).toBeInTheDocument();
    expect(p.getByText("Profit after charges")).toBeInTheDocument();
    expect(p.queryByText("Profit before charges")).toBeNull();
  });

  it("the other views show a habit finding and an honest skill-or-luck reading", async () => {
    await visit();
    const p = within(preview());
    await userEvent.click(p.getByRole("radio", { name: "Habits" }));
    expect(p.getByText("Winners sold early")).toBeInTheDocument();
    await userEvent.click(p.getByRole("radio", { name: "Skill or luck" }));
    expect(p.getByText(/too few trades to tell skill from luck/i)).toBeInTheDocument();
    expect(p.getByText(/Sample data/)).toBeInTheDocument();
  });
});

describe("no outside requests", () => {
  const files = (dir: string): string[] => readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? files(join(dir, e.name)) : [join(dir, e.name)]));
  const own = [...files(join(root, "src/features/landing")), ...files(join(root, "src/features/auth")), join(root, "src/app/PublicShell.tsx"), join(root, "src/styles/landing.css"), join(root, "src/styles/auth.css")]
    .filter((f) => !/\.test\./.test(f));

  it("the rendered page links and loads nothing from another host", async () => {
    await visit();
    for (const el of document.querySelectorAll("[src],[href],[srcset]")) {
      const value = el.getAttribute("src") ?? el.getAttribute("href") ?? el.getAttribute("srcset") ?? "";
      expect(value, el.outerHTML).not.toMatch(/^(https?:)?\/\//);
    }
  });

  it("no source or stylesheet of this feature names a font service, a CDN or a remote url()", () => {
    for (const file of own) {
      const text = readFileSync(file, "utf8");
      expect(text, file).not.toMatch(/googleapis|gstatic|cdnjs|jsdelivr|unpkg|typekit|@import|url\(\s*["']?(https?:)?\/\//i);
      expect(text, file).not.toMatch(/@font-face/);
    }
  });

  it("the hero uses the system display serif already in the tokens, and motion respects the reduced-motion setting", () => {
    const css = readFileSync(join(root, "src/styles/landing.css"), "utf8");
    expect(css).toMatch(/\.land-hero h1[^}]*font-family:\s*var\(--font-display\)/);
    expect(css).toMatch(/prefers-reduced-motion/);
    expect(css).toMatch(/\[data-motion="reduce"\]/);
    expect(readFileSync(join(root, "src/styles/tokens.css"), "utf8")).toMatch(/--font-display:\s*"Iowan Old Style"[^;]*Georgia, serif/);
  });
});
