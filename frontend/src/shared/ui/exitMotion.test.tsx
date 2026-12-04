import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useRef } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { slideOut, useExit, type Leave } from "./exitMotion";

const leave = (el: HTMLElement): Leave[] => [[el, slideOut]];
const onClose = vi.fn();

function Panel() {
  const ref = useRef<HTMLDivElement>(null);
  const close = useExit(ref, onClose, leave);
  return <div ref={ref}><button type="button" onClick={close}>Close</button></div>;
}

/** jsdom has no Web Animations API, so a stub stands in for it; `finish` ends the exit the way the browser would. */
function stubAnimate() {
  let finish: () => void = () => {};
  const animate = vi.fn(() => ({ finished: new Promise<void>((res) => { finish = res; }) }));
  Object.defineProperty(HTMLElement.prototype, "animate", { value: animate, configurable: true, writable: true });
  return { animate, finish: () => finish() };
}

afterEach(() => {
  delete (HTMLElement.prototype as { animate?: unknown }).animate;
  delete document.documentElement.dataset.motion;
  onClose.mockClear();
});

describe("useExit", () => {
  it("plays the exit first and calls onClose only when it has finished", async () => {
    const stub = stubAnimate();
    render(<Panel />);
    await userEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(stub.animate).toHaveBeenCalledTimes(1);
    const [keyframes, timing] = stub.animate.mock.calls[0] as unknown as [Keyframe[], KeyframeAnimationOptions];
    expect(keyframes).toEqual(slideOut);
    expect(timing.duration).toBe(180);
    expect(timing.fill).toBe("forwards");
    expect(onClose).not.toHaveBeenCalled();
    stub.finish();
    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(1));
  });

  it("ignores a second close while the exit is playing", async () => {
    const stub = stubAnimate();
    render(<Panel />);
    const b = screen.getByRole("button", { name: "Close" });
    await userEvent.click(b);
    expect(b.parentElement).toHaveStyle({ pointerEvents: "none" }); // a real second click cannot land, so fire the event directly
    fireEvent.click(b);
    expect(stub.animate).toHaveBeenCalledTimes(1);
    stub.finish();
    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(1));
  });

  it("closes at once when motion is reduced", async () => {
    const stub = stubAnimate();
    document.documentElement.dataset.motion = "reduce";
    render(<Panel />);
    await userEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(stub.animate).not.toHaveBeenCalled();
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("closes at once where the browser has no Web Animations API", async () => {
    render(<Panel />);
    await userEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});

describe("set-up path", () => {
  it("does not pop a step that was already done on the first paint", async () => {
    serve("valued");
    renderApp("/overview");
    await screen.findByRole("list", { name: /of 3 set up/ });
    expect(document.querySelector(".stepper .node.just")).toBeNull();
  });
});
