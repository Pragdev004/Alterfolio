import { useEffect, useState } from "react";

/** Cards inside <main> that fade and rise into view as they are scrolled to. */
const REVEALABLE = ".bento-card, .sec, .state, .privacy, .notices";

/** Staggered entrance reveals. Each revealable card starts as data-rv="pending" and becomes "in" when it enters the viewport; the CSS does
 * the moving (opacity and transform only). It watches <main> for cards that appear later, such as after a refetch. It does nothing when
 * motion is reduced or the browser has no IntersectionObserver, and then every card simply stays visible. */
export function useScrollReveal(reduced: boolean, scope: string) {
  useEffect(() => {
    const main = document.getElementById("main");
    if (!main || reduced || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver((entries) => {
      let n = 0;
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        const el = entry.target as HTMLElement;
        el.style.transitionDelay = `${Math.min(n, 6) * 70}ms`; // cards that arrive together arrive one after another
        el.dataset.rv = "in";
        io.unobserve(el);
        n += 1;
      }
    }, { threshold: 0.1, rootMargin: "0px 0px -5% 0px" });
    const arm = (el: Element) => {
      if (!(el instanceof HTMLElement) || el.dataset.rv) return;
      el.dataset.rv = "pending";
      io.observe(el);
    };
    const scan = (node: Element) => { if (node.matches(REVEALABLE)) arm(node); node.querySelectorAll(REVEALABLE).forEach(arm); };
    scan(main);
    const watch = new MutationObserver((records) => records.forEach((r) => r.addedNodes.forEach((n) => { if (n instanceof Element) scan(n); })));
    watch.observe(main, { childList: true, subtree: true });
    return () => {
      io.disconnect();
      watch.disconnect();
      main.querySelectorAll<HTMLElement>("[data-rv]").forEach((el) => { delete el.dataset.rv; el.style.transitionDelay = ""; });
    };
  }, [reduced, scope]);
}

/** True once the page has scrolled past the top. Uses a zero-height sentinel instead of a scroll listener. */
export function useScrolled(): [(node: HTMLElement | null) => void, boolean] {
  const [node, setNode] = useState<HTMLElement | null>(null);
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    if (!node || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver(([entry]) => setScrolled(entry ? !entry.isIntersecting : false));
    io.observe(node);
    return () => io.disconnect();
  }, [node]);
  return [setNode, scrolled];
}
