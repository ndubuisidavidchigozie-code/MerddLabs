// Google Identity Services token verification and Merdd account primitives.
// This module deliberately contains no client secret: GIS returns an ID token that the
// Worker verifies against Google's tokeninfo endpoint before trusting any identity claims.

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

export async function verifyGoogleIdToken(idToken, env, fetchImpl = fetch) {
  if (typeof idToken !== "string" || idToken.length < 100 || idToken.length > 8192) {
    throw new IdentityError(401, "invalid_google_token");
  }
  if (typeof env.GOOGLE_CLIENT_ID !== "string" || !env.GOOGLE_CLIENT_ID.trim()) {
    throw new IdentityError(503, "google_auth_not_configured");
  }

  const endpoint = new URL("https://oauth2.googleapis.com/tokeninfo");
  endpoint.searchParams.set("id_token", idToken);
  let response;
  try {
    response = await fetchImpl(endpoint, { method: "GET", headers: { "Accept": "application/json" } });
  } catch {
    throw new IdentityError(503, "google_verification_unavailable");
  }
  if (!response.ok) throw new IdentityError(401, "invalid_google_token");

  let claims;
  try { claims = await response.json(); }
  catch { throw new IdentityError(401, "invalid_google_token"); }

  const now = Math.floor(Date.now() / 1000);
  const email = normalizeEmail(claims.email);
  if (
    claims.aud !== env.GOOGLE_CLIENT_ID ||
    !GOOGLE_ISSUERS.has(claims.iss) ||
    !Number.isFinite(Number(claims.exp)) ||
    Number(claims.exp) <= now ||
    !claims.sub ||
    typeof claims.sub !== "string" ||
    claims.sub.length > 255 ||
    claims.email_verified !== "true" ||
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
