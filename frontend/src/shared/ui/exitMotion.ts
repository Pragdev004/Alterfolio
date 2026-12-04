import { useCallback, useRef, type RefObject } from "react";

/** One step of an exit: the element to move and the keyframes from settled to gone. */
export type Leave = readonly [target: Element | null, keyframes: Keyframe[]];

/** Shorter than the 220 to 320 ms entrances: the system is answering a close, nobody is deciding anything. */
const EXIT_MS = 180;

/** The profile switch sets `data-motion="reduce"`; the operating system setting is read directly. Either one means no movement. */
const motionReduced = () =>
  document.documentElement.dataset.motion === "reduce" || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches === true;

/** Each exit retraces its entrance (`slide-in`, `pop`, `notice-in` in panels.css and atelier.css), so a surface leaves the way it came. */
export const slideOut: Keyframe[] = [{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateX(24px)" }];
export const popOut: Keyframe[] = [{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateY(10px) scale(0.98)" }];
export const dropOut: Keyframe[] = [{ opacity: 1, transform: "translate(-50%, 0)" }, { opacity: 0, transform: "translate(-50%, -14px)" }];
export const fadeOut: Keyframe[] = [{ opacity: 1 }, { opacity: 0 }];

/** Returns a `close` that plays the exit, then calls `onClose`. Where the browser has no Web Animations API, or motion is reduced, it calls
 * `onClose` at once, so closing never waits on something that cannot play. Pass module-level `onClose` and `leave` (or memoised ones): a dialog
 * hook re-runs when `close` changes. A second call while the exit is playing is ignored. */
export function useExit(ref: RefObject<HTMLElement | null>, onClose: () => void, leave: (root: HTMLElement) => Leave[]) {
  const leaving = useRef(false);
  return useCallback(() => {
    if (leaving.current) return;
    const root = ref.current;
    if (!root || typeof root.animate !== "function" || motionReduced()) { onClose(); return; }
    leaving.current = true;
    root.style.pointerEvents = "none";
    const easing = getComputedStyle(root).getPropertyValue("--ease").trim() || "ease-out";
    const runs = leave(root).flatMap(([target, keyframes]) => (target ? [target.animate(keyframes, { duration: EXIT_MS, easing, fill: "forwards" }).finished] : []));
    // Resolve either way: a cancelled animation (the surface was unmounted mid-exit) must still hand control back.
    Promise.all(runs).then(onClose, onClose);
  }, [ref, onClose, leave]);
}
