import { act, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { afterEach, describe, expect, it, vi } from "vitest";

import { recordedSources } from "../test/fixtures";
import { serveAuth, signedIn } from "../test/authHandlers";
import { serve } from "../test/handlers";
import { renderApp } from "../test/render";
import { server } from "../test/server";
import { DEFAULT_PROFILE, initialsOf, KEY, setProfile } from "./profile";

const html = () => document.documentElement;
const stored = () => JSON.parse(window.localStorage.getItem(KEY) ?? "{}") as Record<string, unknown>;

afterEach(() => vi.unstubAllGlobals());

describe("theme", () => {
  it("starts dark, and the header toggle flips it and remembers the choice", async () => {
    serve("full");
    renderApp("/overview");
    await vi.waitFor(() => expect(html().dataset.theme).toBe("dark"));
    await userEvent.click(screen.getByRole("button", { name: "Switch to light theme" }));
    expect(html().dataset.theme).toBe("light");
    expect(stored().theme).toBe("light");
    await userEvent.click(screen.getByRole("button", { name: "Switch to dark theme" }));
    expect(html().dataset.theme).toBe("dark");
  });

  it("System follows the operating system", async () => {
    vi.stubGlobal("matchMedia", (q: string) => ({ matches: q.includes("light"), addEventListener() {}, removeEventListener() {} }));
    setProfile({ theme: "system" });
    serve("full");
    renderApp("/overview");
    await vi.waitFor(() => expect(html().dataset.theme).toBe("light"));
  });

  it("a saved theme is applied on the next visit", async () => {
    window.localStorage.setItem(KEY, JSON.stringify({ ...DEFAULT_PROFILE, theme: "light" }));
    serve("full");
    renderApp("/overview");
    await vi.waitFor(() => expect(html().dataset.theme).toBe("light"));
  });

  it("a corrupt or hostile saved profile falls back to defaults and never breaks the page", async () => {
    window.localStorage.setItem(KEY, '{"name": 5, "theme": "neon", "landing": "/evil", "initials": "TOOLONG"}');
    serve("full");
    renderApp("/overview");
    expect(await screen.findByRole("heading", { level: 1, name: "Overview" })).toBeInTheDocument();
    await vi.waitFor(() => expect(html().dataset.theme).toBe("dark"));
    expect(screen.getByText(/Welcome back, Investor/)).toBeInTheDocument();
  });
});

describe("profile panel", () => {
  const open = async () => {
    serve("full");
    server.use(http.get("*/sources", () => HttpResponse.json(recordedSources)));
    const view = renderApp("/overview");
    await userEvent.click(await screen.findByRole("button", { name: /Investor/ }));
    return { ...view, panel: await screen.findByRole("dialog", { name: "Profile and preferences" }) };
  };

  it("opens from the avatar pill, closes with Escape, and returns focus to the pill", async () => {
    const { panel } = await open();
    const pill = screen.getByRole("button", { name: /Investor/ });
    expect(pill).toHaveAttribute("aria-expanded", "true");
    expect(panel).toBeInTheDocument();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog", { name: "Profile and preferences" })).toBeNull();
    expect(pill).toHaveFocus();
  });

  it("a new name shows in the top bar and the greeting at once, and is kept for the next visit", async () => {
    const { panel } = await open();
    await userEvent.type(within(panel).getByLabelText("Display name"), "Asha Rao");
    await userEvent.type(within(panel).getByLabelText("Investor label"), "Long-term, index first");
    expect(screen.getByRole("button", { name: /Asha Rao/ })).toBeInTheDocument();
    expect(screen.getByText(/Welcome back, Asha Rao/)).toBeInTheDocument();
    expect(screen.getAllByText(/Long-term, index first/).length).toBeGreaterThanOrEqual(2); // the greeting and the panel card
    expect(stored()).toMatchObject({ name: "Asha Rao", label: "Long-term, index first" });
  });

  it("initials come from the name unless typed, and are capped at two letters", () => {
    expect(initialsOf({ ...DEFAULT_PROFILE, name: "Asha Rao" })).toBe("AR");
    expect(initialsOf({ ...DEFAULT_PROFILE, name: "Madonna" })).toBe("MA");
    expect(initialsOf({ ...DEFAULT_PROFILE })).toBe("IN");
    expect(initialsOf({ ...DEFAULT_PROFILE, name: "Asha Rao", initials: "xy" })).toBe("XY");
  });

  it("the theme radios and the reduced-motion switch apply immediately", async () => {
    const { panel } = await open();
    await userEvent.click(within(panel).getByRole("radio", { name: "Light" }));
    expect(html().dataset.theme).toBe("light");
    await userEvent.click(within(panel).getByRole("checkbox", { name: /Reduce motion/ }));
    expect(html().dataset.motion).toBe("reduce");
    expect(stored()).toMatchObject({ theme: "light", reducedMotion: true });
    await userEvent.click(within(panel).getByRole("button", { name: "Reset preferences" }));
    expect(html().dataset.motion).toBe("auto");
    expect(html().dataset.theme).toBe("dark");
  });

  it("the app opens on the chosen default view", async () => {
    serve("full");
    serveAuth({ me: signedIn({ default_landing_view: "/sources" }) });
    const { router } = renderApp("/");
    await screen.findByRole("heading", { level: 1, name: /Sources/ });
    expect(router.state.location.pathname).toBe("/sources");
  });

  it("the trust summary is read-only and shows a masked PAN, never a full one, and never a password", async () => {
    const { panel } = await open();
    const trust = within(panel).getByRole("region", { name: "Trust summary" });
    expect(await within(trust).findByText(/Masked only: XXXXX1234E/)).toBeInTheDocument();
    expect(trust).toHaveTextContent("Never stored or logged");
    expect(within(trust).queryByRole("textbox")).toBeNull();
    expect(within(trust).queryByLabelText(/password/i)).toBeNull();
    expect(JSON.stringify(stored())).not.toMatch(/XXXXX|[A-Z]{5}\d{4}[A-Z]/); // the profile never holds a PAN
  });

  it("opening the Copilot closes the profile panel, and the other way round", async () => {
    await open();
    await userEvent.click(screen.getByRole("button", { name: "Ask About Your Numbers" }));
    expect(screen.queryByRole("dialog", { name: "Profile and preferences" })).toBeNull();
    expect(await screen.findByRole("complementary", { name: "Copilot" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Investor/ }));
    expect(screen.queryByRole("complementary", { name: "Copilot" })).toBeNull();
    expect(screen.getByRole("dialog", { name: "Profile and preferences" })).toBeInTheDocument();
  });
});

describe("scroll reveal", () => {
  class FakeIO {
    static instances: FakeIO[] = [];
    seen = new Set<Element>();
    constructor(readonly cb: IntersectionObserverCallback) { FakeIO.instances.push(this); }
    observe = (el: Element) => { this.seen.add(el); };
    unobserve = (el: Element) => { this.seen.delete(el); };
    disconnect = () => { this.seen.clear(); };
    fire(el: Element, isIntersecting: boolean) { this.cb([{ target: el, isIntersecting } as IntersectionObserverEntry], this as unknown as IntersectionObserver); }
  }

  it("cards start pending and arrive in when scrolled to, one after another", async () => {
    FakeIO.instances = [];
    vi.stubGlobal("IntersectionObserver", FakeIO);
    serve("valued");
    renderApp("/overview");
    await screen.findByRole("heading", { name: "Portfolio value and performance" });
    const reveal = FakeIO.instances.find((i) => [...i.seen].some((el) => el.classList.contains("bento-card")))!;
    const cards = [...reveal.seen] as HTMLElement[];
    expect(cards.length).toBeGreaterThan(3);
    expect(cards.every((c) => c.dataset.rv === "pending")).toBe(true);
    act(() => reveal.fire(cards[0]!, true));
    expect(cards[0]!.dataset.rv).toBe("in");
    expect(cards[1]!.dataset.rv).toBe("pending");
  });

  it("with reduced motion nothing is hidden or watched", async () => {
    FakeIO.instances = [];
    vi.stubGlobal("IntersectionObserver", FakeIO);
    setProfile({ reducedMotion: true });
    serve("valued");
    renderApp("/overview");
    await screen.findByRole("heading", { name: "Portfolio value and performance" });
    expect(document.querySelectorAll("[data-rv]")).toHaveLength(0);
    expect(FakeIO.instances.some((i) => [...i.seen].some((el) => el.classList.contains("bento-card")))).toBe(false);
  });
});
