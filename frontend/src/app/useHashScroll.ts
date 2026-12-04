import { useEffect } from "react";
import { useLocation } from "react-router-dom";

/** Scrolls to the element a link's `#hash` names. The target may not exist yet (its data is still loading), so it keeps looking for a moment. */
export function useHashScroll(reduced: boolean) {
  const { hash, pathname } = useLocation();
  useEffect(() => {
    if (!hash) return;
    const id = decodeURIComponent(hash.slice(1));
    let tries = 0;
    let timer = 0;
    const go = () => {
      const el = document.getElementById(id);
      if (el) { el.scrollIntoView?.({ block: "start", behavior: reduced ? "auto" : "smooth" }); return; }
      tries += 1;
      if (tries < 14) timer = window.setTimeout(go, 150);
    };
    go();
    return () => window.clearTimeout(timer);
  }, [hash, pathname, reduced]);
}
