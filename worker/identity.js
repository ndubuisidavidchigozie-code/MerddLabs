// Google Identity Services ID-token verification and Merdd account primitives.
// Verify the JWT signature against Google's published signing keys; no client secret is used.

export const ROLES = Object.freeze({ STUDENT: "STUDENT", ADMINISTRATOR: "ADMINISTRATOR" });
export const ACCOUNT_STATES = Object.freeze({ ACTIVE: "ACTIVE", SUSPENDED: "SUSPENDED" });
export const AVATAR_IDS = Object.freeze([
  "knight", "owl", "eagle", "star", "bulb",
  "crown", "fox", "mountain", "telescope", "phoenix",
  "hourglass", "rook", "atom", "lightning", "chess-piece",
  "infinity", "wolf", "gear", "diamond", "upward-arrow"
]);

const GOOGLE_ISSUERS = new Set(["accounts.google.com", "https://accounts.google.com"]);
const EMAIL_RE = /^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$/;
const GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs";
let cachedGoogleKeys = null;
let googleKeysExpireAt = 0;

export function normalizeEmail(value) {
  return typeof value === "string" ? value.trim().toLowerCase() : "";
}

export function validateDisplayName(value) {
  if (typeof value !== "string") return null;
  const name = value.normalize("NFKC").trim().replace(/\\s+/g, " ");
  if (name.length < 2 || name.length > 32) return null;
  if (!/^[\\p{L}\\p{N}][\\p{L}\\p{N} ._'’-]*$/u.test(name)) return null;
  return name;
}

function decodeBase64Url(value) {
  const normalized = String(value || "").replace(/-/g, "+").replace(/_/g, "/");
  const padded = normalized + "=".repeat((4 - normalized.length % 4) % 4);
  const binary = atob(padded);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

function decodeJwtPart(value) {
  return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(decodeBase64Url(value)));
}

async function googleSigningKeys(fetchImpl) {
  if (cachedGoogleKeys && Date.now() < googleKeysExpireAt) return cachedGoogleKeys;
  let response;
  try {
    response = await fetchImpl(GOOGLE_JWKS_URL, { method: "GET", headers: { "Accept": "application/json" } });
  } catch {
    throw new IdentityError(503, "google_verification_unavailable");
  }
  if (!response.ok) throw new IdentityError(503, "google_verification_unavailable");
  let payload;
  try { payload = await response.json(); }
  catch { throw new IdentityError(503, "google_verification_unavailable"); }
  if (!payload || !Array.isArray(payload.keys) || payload.keys.length === 0) {
    throw new IdentityError(503, "google_signing_keys_unavailable");
  }
  const cacheControl = response.headers.get("Cache-Control") || "";
  const maxAge = Number((cacheControl.match(/max-age=(\\d+)/i) || [])[1] || 3600);
  cachedGoogleKeys = payload.keys;
  googleKeysExpireAt = Date.now() + Math.max(60, Math.min(maxAge, 86400)) * 1000;
  return cachedGoogleKeys;
}

export async function verifyGoogleIdToken(idToken, env, expectedNonce, fetchImpl = fetch) {
  if (typeof idToken !== "string" || idToken.length < 100 || idToken.length > 8192) {
    throw new IdentityError(401, "invalid_google_token");
  }
  if (typeof env.GOOGLE_CLIENT_ID !== "string" || !env.GOOGLE_CLIENT_ID.trim()) {
    throw new IdentityError(503, "google_auth_not_configured");
  }
  if (typeof expectedNonce !== "string" || expectedNonce.length < 16 || expectedNonce.length > 256) {
    throw new IdentityError(400, "nonce_required");
  }

  const parts = idToken.split(".");
  if (parts.length !== 3) throw new IdentityError(401, "invalid_google_token");
  let header;
  let claims;
  let signature;
  try {
    header = decodeJwtPart(parts[0]);
    claims = decodeJwtPart(parts[1]);
    signature = decodeBase64Url(parts[2]);
  } catch {
    throw new IdentityError(401, "invalid_google_token");
  }
  if (!header || header.alg !== "RS256" || typeof header.kid !== "string") {
    throw new IdentityError(401, "invalid_google_token");
  }

  const keys = await googleSigningKeys(fetchImpl);
  const jwk = keys.find((key) => key && key.kid === header.kid && key.kty === "RSA" && key.use === "sig");
  if (!jwk) {
    cachedGoogleKeys = null;
    googleKeysExpireAt = 0;
    throw new IdentityError(401, "unknown_google_signing_key");
  }

  let key;
  let signatureValid = false;
  try {
    key = await crypto.subtle.importKey(
      "jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]
    );
    signatureValid = await crypto.subtle.verify(
      "RSASSA-PKCS1-v1_5", key, signature, new TextEncoder().encode(parts[0] + "." + parts[1])
    );
  } catch {
    throw new IdentityError(401, "invalid_google_signature");
  }
  if (!signatureValid) throw new IdentityError(401, "invalid_google_signature");

  const now = Math.floor(Date.now() / 1000);
  const email = normalizeEmail(claims.email);
  const verifiedEmail = claims.email_verified === true || claims.email_verified === "true";
  if (
    !GOOGLE_ISSUERS.has(claims.iss) ||
    claims.aud !== env.GOOGLE_CLIENT_ID ||
    !Number.isFinite(Number(claims.exp)) ||
    Number(claims.exp) <= now ||
    !Number.isFinite(Number(claims.iat)) ||
    Number(claims.iat) > now + 60 ||
    !claims.sub || typeof claims.sub !== "string" || claims.sub.length > 255 ||
    claims.nonce !== expectedNonce ||
    !verifiedEmail ||
    !EMAIL_RE.test(email)
  ) {
    throw new IdentityError(401, "unverified_google_identity");
  }

  return Object.freeze({
    googleSub: claims.sub,
    email,
    emailVerified: true,
    displayName: typeof claims.name === "string" ? claims.name.slice(0, 120) : "",
    picture: typeof claims.picture === "string" ? claims.picture.slice(0, 2048) : ""
  });
}

export class IdentityError extends Error {
  constructor(status, code) {
    super(code);
    this.name = "IdentityError";
    this.status = status;
    this.code = code;
  }
}

export function isValidAvatarId(value) {
  return typeof value === "string" && AVATAR_IDS.includes(value);
}
