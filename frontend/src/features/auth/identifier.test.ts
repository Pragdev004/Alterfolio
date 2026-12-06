import { describe, expect, it } from "vitest";

import { identifierFor, validateIdentifier } from "./identifier";

describe("phone numbers", () => {
  it.each(["9876543210", "+919876543210", "919876543210", "09876543210", " +91 98765-43210 ", "+91 (98765) 43210"])("accepts %s", (raw) => {
    expect(validateIdentifier("phone", raw)).toBeNull();
    expect(identifierFor("phone", raw)).toBe("+919876543210");
  });

  it.each(["", "12345", "5876543210", "98765432101", "+14155550123", "+91 98765 4321", "98765abcde"])("rejects %s with one plain sentence", (raw) => {
    expect(validateIdentifier("phone", raw)).toBe("Enter a 10-digit Indian mobile number that starts with 6, 7, 8 or 9.");
  });
});

describe("email addresses", () => {
  it("accepts an address and sends it trimmed and lower-cased", () => {
    expect(validateIdentifier("email", "  Asha.K@Gmail.com ")).toBeNull();
    expect(identifierFor("email", "  Asha.K@Gmail.com ")).toBe("asha.k@gmail.com");
  });

  it.each(["", "plain", "a@b", "@gmail.com", "a@@gmail.com", "a b@gmail.com", "a@gmail..com"])("rejects %s", (raw) => {
    expect(validateIdentifier("email", raw)).toBe("Enter a valid email address, for example you@gmail.com.");
  });
});
