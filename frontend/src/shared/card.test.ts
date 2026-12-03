import { afterEach, describe, expect, it, vi } from "vitest";

import { recordedCard } from "../test/fixtures";
import { downloadBlob, renderCardPng } from "./card";

/** A canvas double that records every string drawn. Text width is a fixed 7px per character so wrapping is predictable. */
function stubCanvas(drawn: string[], ctxAvailable = true) {
  const ctx = {
    font: "", fillStyle: "", strokeStyle: "", textAlign: "left",
    measureText: (t: string) => ({ width: t.length * 7 }),
    fillText: (t: string) => { drawn.push(t); },
    fillRect: vi.fn(), beginPath: vi.fn(), moveTo: vi.fn(), lineTo: vi.fn(), stroke: vi.fn(),
  };
  const canvas = { width: 0, height: 0, getContext: () => (ctxAvailable ? ctx : null), toBlob: (cb: (b: Blob | null) => void) => cb(new Blob(["png"], { type: "image/png" })) };
  const real = document.createElement.bind(document);
  vi.spyOn(document, "createElement").mockImplementation(((tag: string) => (tag === "canvas" ? canvas : real(tag))) as typeof document.createElement);
  return canvas;
}

afterEach(() => vi.restoreAllMocks());

describe("renderCardPng", () => {
  it("draws the server's strings and nothing the client made up", async () => {
    const drawn: string[] = [];
    const canvas = stubCanvas(drawn);
    const blob = await renderCardPng(recordedCard);
    expect(blob.type).toBe("image/png");
    const text = drawn.join(" ");
    for (const l of recordedCard.lines) {
      expect(drawn).toContain(l.label);
      expect(drawn).toContain(l.value); // the server's display string, drawn as given
    }
    expect(drawn).toContain(recordedCard.title);
    expect(drawn).toContain(recordedCard.footer);
    expect(text).toContain(`As of ${recordedCard.as_of_display}`);
    for (const d of recordedCard.disclosures) expect(text.replace(/\s+/g, " ")).toContain(d.slice(0, 30));
    expect(canvas.height).toBeGreaterThan(300); // sized to the content
  });

  it("every drawn string is a server string, a fixed label or a wrapped piece of one", async () => {
    const drawn: string[] = [];
    stubCanvas(drawn);
    await renderCardPng(recordedCard);
    const allowed = [recordedCard.title, recordedCard.footer, recordedCard.as_of_display, "Read with care",
      ...recordedCard.lines.flatMap((l) => [l.label, l.value, l.note ?? ""]), ...recordedCard.disclosures].join(" ").replace(/\s+/g, " ");
    for (const piece of drawn) expect(allowed).toContain(piece.replace(/^As of /, ""));
  });

  it("says so when the browser cannot draw", async () => {
    stubCanvas([], false);
    await expect(renderCardPng(recordedCard)).rejects.toThrow("cannot draw");
  });

  it("carries no PAN, ISIN or account name", () => {
    const text = JSON.stringify(recordedCard);
    expect(text).not.toMatch(/XXXXX\d{4}[A-Z]/);
    expect(text).not.toMatch(/\bINE[0-9A-Z]{9}\b|\bZZ0[0-9A-Z]{9}\b/);
  });
});

describe("downloadBlob", () => {
  it("hands the file to the browser locally and releases the URL", () => {
    const create = vi.fn(() => "blob:local");
    const revoke = vi.fn();
    Object.assign(URL, { createObjectURL: create, revokeObjectURL: revoke });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    downloadBlob(new Blob(["x"]), "card.png");
    expect(create).toHaveBeenCalledTimes(1);
    expect(click).toHaveBeenCalledTimes(1);
    expect(revoke).toHaveBeenCalledWith("blob:local");
  });
});
