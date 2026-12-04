import { Moon, Sun } from "@phosphor-icons/react";

import { displayName, initialsOf, resolveTheme, setProfile, useProfile } from "./profile";

/** One click flips between dark and light. "System" is chosen in the profile panel. */
export function ThemeToggle() {
  const [p] = useProfile();
  const now = resolveTheme(p.theme);
  const next = now === "dark" ? "light" : "dark";
  return (
    <button type="button" className="icon-btn theme-toggle" aria-label={`Switch to ${next} theme`} title={`Switch to ${next} theme`} onClick={() => setProfile({ theme: next })}>
      {now === "dark" ? <Sun size={18} aria-hidden /> : <Moon size={18} aria-hidden />}
    </button>
  );
}

/** Avatar and name in the top-right; opens the profile panel. Reads the same store as the panel, so a change shows at once. */
export function ProfilePill({ open, onClick }: { open: boolean; onClick: () => void }) {
  const [p] = useProfile();
  return (
    <button type="button" className="profile-pill" aria-haspopup="dialog" aria-expanded={open} aria-controls="profile" onClick={onClick}>
      <span className="avatar" aria-hidden="true">{initialsOf(p)}</span>
      <span className="profile-pill-name">{displayName(p)}</span>
    </button>
  );
}
