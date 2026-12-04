import { useEffect, useSyncExternalStore } from "react";

/** The user's own preferences, kept in this browser only (localStorage). It never holds a PAN, a CAS password or any ledger figure. */
export type ThemePref = "dark" | "light" | "system";
export type Landing = "/overview" | "/holdings" | "/sources";

export interface Profile {
  name: string;
  label: string;
  initials: string;
  theme: ThemePref;
  reducedMotion: boolean;
  landing: Landing;
}

export const LANDINGS: readonly { path: Landing; label: string }[] = [
  { path: "/overview", label: "Overview" },
  { path: "/holdings", label: "Audit & Holdings" },
  { path: "/sources", label: "Sources & CAS Vault" },
];

export const DEFAULT_PROFILE: Profile = { name: "", label: "", initials: "", theme: "dark", reducedMotion: false, landing: "/overview" };
export const KEY = "alterfolio.profile";
const THEMES: readonly ThemePref[] = ["dark", "light", "system"];

/** Anything read from storage is checked field by field; a bad field falls back to its default, never throws. */
function sanitize(raw: unknown): Profile {
  const r = (typeof raw === "object" && raw !== null ? raw : {}) as Record<string, unknown>;
  const text = (v: unknown, max: number) => (typeof v === "string" ? v.slice(0, max) : "");
  return {
    name: text(r.name, 40),
    label: text(r.label, 60),
    initials: text(r.initials, 2).toUpperCase(),
    theme: THEMES.find((t) => t === r.theme) ?? DEFAULT_PROFILE.theme,
    reducedMotion: r.reducedMotion === true,
    landing: LANDINGS.find((l) => l.path === r.landing)?.path ?? DEFAULT_PROFILE.landing,
  };
}

function read(): Profile {
  try {
    const raw = window.localStorage.getItem(KEY);
    return sanitize(raw ? JSON.parse(raw) : {});
  } catch {
    return { ...DEFAULT_PROFILE }; // storage blocked or corrupt: defaults, and the page still works
  }
}

let cache: Profile | null = null;
const listeners = new Set<() => void>();
const subscribe = (l: () => void) => { listeners.add(l); return () => { listeners.delete(l); }; };

export const getProfile = (): Profile => (cache ??= read());

export function setProfile(patch: Partial<Profile>) {
  cache = sanitize({ ...getProfile(), ...patch });
  try {
    window.localStorage.setItem(KEY, JSON.stringify(cache));
  } catch {
    /* the change still applies for this visit */
  }
  listeners.forEach((l) => l());
}

export const resetProfile = () => setProfile({ ...DEFAULT_PROFILE });

/** Tests clear storage between cases; this drops the in-memory copy so the next read starts clean. */
export function resetProfileStore() {
  cache = null;
  listeners.forEach((l) => l());
}

export function useProfile() {
  return [useSyncExternalStore(subscribe, getProfile, getProfile), setProfile] as const;
}

export const displayName = (p: Profile) => p.name.trim() || "Investor";
export const initialsOf = (p: Profile) => {
  const typed = p.initials.trim();
  if (typed) return typed.toUpperCase();
  const words = displayName(p).split(/\s+/).filter(Boolean);
  return (words.length > 1 ? `${words[0]![0]}${words[words.length - 1]![0]}` : (words[0] ?? "I").slice(0, 2)).toUpperCase();
};

const prefersLight = () => window.matchMedia?.("(prefers-color-scheme: light)").matches === true;
export const resolveTheme = (pref: ThemePref): "dark" | "light" => (pref === "system" ? (prefersLight() ? "light" : "dark") : pref);
export const systemPrefersReducedMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches === true;

/** Writes the preferences onto <html>, which is where the CSS reads them. A short class lets the theme change fade instead of snap. */
export function useApplyPreferences(p: Profile) {
  useEffect(() => {
    const root = document.documentElement;
    const apply = () => { root.dataset.theme = resolveTheme(p.theme); };
    if (root.dataset.theme && root.dataset.theme !== resolveTheme(p.theme) && !p.reducedMotion && !systemPrefersReducedMotion()) {
      root.classList.add("theme-fade");
      window.setTimeout(() => root.classList.remove("theme-fade"), 260);
    }
    apply();
    if (p.theme !== "system" || !window.matchMedia) return;
    const mq = window.matchMedia("(prefers-color-scheme: light)");
    mq.addEventListener?.("change", apply);
    return () => mq.removeEventListener?.("change", apply);
  }, [p.theme, p.reducedMotion]);
  useEffect(() => {
    document.documentElement.dataset.motion = p.reducedMotion ? "reduce" : "auto";
  }, [p.reducedMotion]);
}

/** True when motion should be skipped: the user's own switch, or the operating system's setting. */
export const motionIsReduced = (p: Profile) => p.reducedMotion || systemPrefersReducedMotion();
