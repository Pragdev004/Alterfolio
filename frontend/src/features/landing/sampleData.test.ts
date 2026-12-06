import { describe, expect, it } from "vitest";

import { SAMPLE_NET } from "./sampleData";

/** The sample is text, so this reads the rupee amounts back as whole numbers to prove the preview adds up. Test code only. */
const rupees = (text: string) => Number(text.replace(/[^\d]/g, ""));

describe("the sample figures agree with each other", () => {
  it("the five charges add up to the total, and the total is what separates before from after", () => {
    expect(SAMPLE_NET.charges.reduce((sum, c) => sum + rupees(c.value), 0)).toBe(rupees(SAMPLE_NET.totalCharges));
    expect(rupees(SAMPLE_NET.before) - rupees(SAMPLE_NET.totalCharges)).toBe(rupees(SAMPLE_NET.after));
  });
});
