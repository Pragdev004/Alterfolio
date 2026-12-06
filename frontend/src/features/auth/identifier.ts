/** The same shape rules as the server (backend/app/domain/auth.py), so a typo is caught before a code is asked for.
 * The server re-checks everything; this only saves a round trip. */
export type Channel = "phone" | "email";

const PHONE = /^(?:\+91|91|0)?([6-9][0-9]{9})$/;
const EMAIL = /^[a-z0-9._%+-]{1,64}@(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$/;

const PHONE_HINT = "Enter a 10-digit Indian mobile number that starts with 6, 7, 8 or 9.";
const EMAIL_HINT = "Enter a valid email address, for example you@gmail.com.";

const phoneDigits = (raw: string) => PHONE.exec(raw.trim().replace(/[ ()-]/g, ""))?.[1] ?? null;
const emailOf = (raw: string) => {
  const value = raw.trim().toLowerCase();
  return value.length <= 254 && EMAIL.test(value) ? value : null;
};

/** null = fine, otherwise the sentence to show under the field. */
export function validateIdentifier(channel: Channel, raw: string): string | null {
  if (channel === "phone") return phoneDigits(raw) ? null : PHONE_HINT;
  return emailOf(raw) ? null : EMAIL_HINT;
}

/** The value sent to the server: +91XXXXXXXXXX or a lower-case address. Call only after validateIdentifier returned null. */
export function identifierFor(channel: Channel, raw: string): string {
  if (channel === "phone") return `+91${phoneDigits(raw) ?? ""}`;
  return emailOf(raw) ?? "";
}
