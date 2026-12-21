// Signed session cookie for the single Seedface user.
// Value: "<expiry unix seconds>.<HMAC-SHA256 of 'v1.<expiry>' with SESSION_SECRET, base64url>"
// No database: rotating SESSION_SECRET signs everyone out.

export const SESSION_COOKIE = "sf_session";
export const SESSION_DAYS = 30;

const enc = new TextEncoder();

function b64url(buf: ArrayBuffer): string {
  let s = "";
  for (const b of new Uint8Array(buf)) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

async function hmac(secret: string, data: string): Promise<string> {
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, [
    "sign",
  ]);
  return b64url(await crypto.subtle.sign("HMAC", key, enc.encode(data)));
}

/** Compare two strings in time that does not depend on where they differ. */
export function safeEqual(a: string, b: string): boolean {
  const x = enc.encode(a);
  const y = enc.encode(b);
  let diff = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) diff |= (x[i] ?? 0) ^ (y[i] ?? 0);
  return diff === 0;
}

export async function makeSession(secret: string, now = Date.now(), days = SESSION_DAYS): Promise<string> {
  const exp = Math.floor(now / 1000) + days * 86400;
  return `${exp}.${await hmac(secret, `v1.${exp}`)}`;
}

export async function verifySession(value: string | undefined, secret: string | undefined, now = Date.now()) {
  if (!value || !secret) return false;
  const [expStr, sig, extra] = value.split(".");
  if (!expStr || !sig || extra !== undefined || !/^\d{1,12}$/.test(expStr)) return false;
  if (Number(expStr) * 1000 < now) return false;
  return safeEqual(sig, await hmac(secret, `v1.${expStr}`));
}

/** Password check that takes the same time whatever the guess, via HMAC of both sides. */
export async function passwordMatches(guess: string, password: string, secret: string): Promise<boolean> {
  const [a, b] = await Promise.all([hmac(secret, `pw.${guess}`), hmac(secret, `pw.${password}`)]);
  return safeEqual(a, b);
}
