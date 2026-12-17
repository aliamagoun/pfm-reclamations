// Session de démo : cookie « expiration.signature » signé en HMAC-SHA256 (Web Crypto),
// utilisable à la fois dans proxy.ts et dans les route handlers.

export const SESSION_COOKIE = "demo_session";
export const SESSION_TTL_S = 12 * 3600;

const encoder = new TextEncoder();

function toBase64Url(buffer: ArrayBuffer): string {
  let binary = "";
  for (const byte of new Uint8Array(buffer)) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function sessionSecret(): string | null {
  const secret = process.env.SESSION_SECRET ?? "";
  return secret.length >= 32 ? secret : null;
}

async function sign(secret: string, data: string): Promise<string> {
  const key = await crypto.subtle.importKey(
    "raw", encoder.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return toBase64Url(await crypto.subtle.sign("HMAC", key, encoder.encode(data)));
}

// Comparaison en temps constant de deux chaînes de même nature.
function sameString(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

export async function createSession(secret: string): Promise<string> {
  const expires = String(Math.floor(Date.now() / 1000) + SESSION_TTL_S);
  return `${expires}.${await sign(secret, expires)}`;
}

export async function verifySession(secret: string, value: string | undefined): Promise<boolean> {
  if (!value) return false;
  const [expires, signature] = value.split(".");
  if (!expires || !signature || Number(expires) < Date.now() / 1000) return false;
  return sameString(signature, await sign(secret, expires));
}

// Compare le mot de passe saisi au mot de passe attendu sans fuite par le temps de réponse.
export async function checkPassword(secret: string, given: string, expected: string) {
  return sameString(await sign(secret, given), await sign(secret, expected));
}
