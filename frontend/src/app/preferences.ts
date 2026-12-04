import { useCallback, useState } from "react";

const KEY = "alterfolio.gShortcuts";

function read(): boolean {
  try {
    return window.localStorage.getItem(KEY) !== "off";
  } catch {
    return true; // storage can be blocked; the default is on
  }
}

/** The `g`-shortcuts setting, remembered in this browser only. */
export function useGShortcutsSetting() {
  const [enabled, setEnabled] = useState(read);
  const update = useCallback((next: boolean) => {
    setEnabled(next);
    try {
      window.localStorage.setItem(KEY, next ? "on" : "off");
    } catch {
      /* the choice still applies for this visit */
    }
  }, []);
  return [enabled, update] as const;
}

const STRIP_KEY = "alterfolio.orientation";

/** Whether the "what Alterfolio does" strip is open. Remembered in this browser only; open on a first visit. */
export function useOrientationOpen() {
  const [open, setOpen] = useState(() => {
    try {
      const saved = window.localStorage.getItem(STRIP_KEY);
      if (saved) return saved !== "closed";
    } catch {
      /* storage blocked: fall through to the default */
    }
    return !window.matchMedia?.("(max-width: 699px)").matches; // a phone starts with the strip collapsed
  });
  const update = useCallback((next: boolean) => {
    setOpen(next);
    try {
      window.localStorage.setItem(STRIP_KEY, next ? "open" : "closed");
    } catch {
      /* the choice still applies for this visit */
    }
  }, []);
  return [open, update] as const;
}

const SIDEBAR_KEY = "alterfolio.sidebar";

/** Whether the left sidebar is collapsed to icons. Remembered in this browser only; expanded on a first visit. */
export function useSidebarCollapsed() {
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem(SIDEBAR_KEY) === "collapsed";
    } catch {
      return false;
    }
  });
  const update = useCallback((next: boolean) => {
    setCollapsed(next);
    try {
      window.localStorage.setItem(SIDEBAR_KEY, next ? "collapsed" : "expanded");
    } catch {
      /* the choice still applies for this visit */
    }
  }, []);
  return [collapsed, update] as const;
}
