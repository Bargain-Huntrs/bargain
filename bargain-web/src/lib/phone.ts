/**
 * Lenient phone input → E.164, mirroring the API's normalize_phone.
 * Accepts "+<intn'l digits>" directly, or a bare/formatted US/Canada number
 * (10 digits, or 11 starting with 1) and prepends +1. Returns null when the
 * input can't be normalized.
 */
export function normalizePhone(input: string): string | null {
  const v = input.trim();
  if (!v) return null;
  const digits = v.replace(/\D/g, "");
  let e164: string | null = null;
  if (v.startsWith("+")) {
    e164 = "+" + digits;
  } else if (digits.length === 11 && digits[0] === "1" && "23456789".includes(digits[1])) {
    e164 = "+" + digits;
  } else if (digits.length === 10 && "23456789".includes(digits[0])) {
    e164 = "+1" + digits;
  }
  return e164 && /^\+[1-9]\d{6,14}$/.test(e164) ? e164 : null;
}
