import type { Account, ProfilePatch } from "../shared/api/auth";
import { LANDINGS, type Landing, type Profile } from "./profile";

/** How the profile kept in this browser maps onto the stored account, and back. Blank text means "not set" on the server. */
const text = (value: string) => value.trim() || null;

export const patchFromProfile = (p: Profile): ProfilePatch => ({
  display_name: text(p.name), investor_label: text(p.label), avatar_initials: text(p.initials), theme_preference: p.theme,
  reduced_motion: p.reducedMotion, default_landing_view: p.landing,
});

export const profileFromAccount = (a: Account): Partial<Profile> => ({
  name: a.display_name ?? "", label: a.investor_label ?? "", initials: a.avatar_initials ?? "", theme: a.theme_preference,
  reducedMotion: a.reduced_motion, landing: (LANDINGS.find((l) => l.path === a.default_landing_view)?.path ?? "/overview") as Landing,
});

/** Only the fields where this browser differs from the account, so a save never overwrites something it did not change. */
export function diffFromAccount(p: Profile, a: Account): ProfilePatch {
  const want = patchFromProfile(p);
  const out: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(want)) {
    if (value !== (a as unknown as Record<string, unknown>)[key]) out[key] = value; // ProfilePatch and Account share these field names
  }
  return out as ProfilePatch;
}
