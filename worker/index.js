import { LabRoom } from "./lab-room.js";
import { verifyGoogleIdToken, IdentityError } from "./identity.js";
import { hashAccountPassword, validateAccountPassword } from "./password.js";

export { LabRoom };

const MAX_RECORD_BYTES = 128 * 1024;
const MAX_REQUEST_BYTES = MAX_RECORD_BYTES + 1024;
const MAX_BATCH_REQUEST_BYTES = 512 * 1024;
const ALLOWED_METHODS = "GET, POST, OPTIONS";
const ALLOWED_HEADERS = "Authorization, Content-Type";
const SESSION_TTL_SECONDS = 30 * 24 * 60 * 60;
const SESSION_ISSUER = "merdd-labs";

function securityHeaders(headers = new Headers()) {
  headers.set("X-Content-Type-Options", "nosniff");
  headers.set("X-Frame-Options", "DENY");
  headers.set("Referrer-Policy", "no-referrer");
  headers.set("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'; base-uri 'none'");
  headers.set("Cache-Control", "no-store");
  return headers;
}

function jsonResponse(payload, status, origin = null, extraHeaders = {}) {
  const headers = securityHeaders(new Headers({
    "Content-Type": "application/json; charset=utf-8",
    ...extraHeaders,
  }));
  if (origin) {
    headers.set("Access-Control-Allow-Origin", origin);
    headers.set("Access-Control-Expose-Headers", "Retry-After");
    headers.set("Vary", "Origin");
  }
  return new Response(JSON.stringify(payload), { status, headers });
}

function configuredOrigin(env) {
  const value = env.MERDD_ALLOWED_ORIGIN;
  if (typeof value !== "string" || value.length === 0 || value.includes("*")) return null;
  try {
    const url = new URL(value);
    if ((url.protocol !== "https:" && url.protocol !== "http:") || url.origin !== value) return null;
    return value;
  } catch {
    return null;
  }
}

function originDecision(request, env) {
  const requestOrigin = request.headers.get("Origin");
  const allowOrigin = configuredOrigin(env);
  if (requestOrigin !== null && (allowOrigin === null || requestOrigin !== allowOrigin)) {
    return { ok: false, allowOrigin: null };
  }
  return { ok: true, allowOrigin: requestOrigin !== null ? allowOrigin : null };
}

async function readBoundedBody(request, maxBytes) {
  const declaredLength = request.headers.get("Content-Length");
  if (declaredLength !== null) {
    const parsedLength = Number(declaredLength);
    if (!Number.isSafeInteger(parsedLength) || parsedLength < 0) {
      throw new HttpError(400, "bad_request");
    }
    if (parsedLength > maxBytes) throw new HttpError(413, "payload_too_large");
  }
  if (!request.body) return new Uint8Array();
  const reader = request.body.getReader();
  const chunks = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > maxBytes) {
        await reader.cancel();
        throw new HttpError(413, "payload_too_large");
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return bytes;
}

class HttpError extends Error {
  constructor(status, code) {
    super(code);
    this.status = status;
    this.code = code;
  }
}

function isJsonRequest(request) {
  const contentType = request.headers.get("Content-Type") || "";
  return /^application\/json(?:\s*;|$)/i.test(contentType);
}

function constantTimeEqual(candidate, secret) {
  if (typeof secret !== "string" || secret.length === 0 || typeof candidate !== "string") return false;
  const length = Math.max(candidate.length, secret.length);
  let diff = candidate.length ^ secret.length;
  for (let i = 0; i < length; i += 1) {
    diff |= (candidate.charCodeAt(i) || 0) ^ (secret.charCodeAt(i) || 0);
  }
  return diff === 0;
}

function bearerToken(header) {
  if (typeof header !== "string") return "";
  const match = /^Bearer ([^\s]+)$/i.exec(header);
  return match ? match[1] : "";
}

function sessionTokenFromSocket(request) {
  const protocols = (request.headers.get("Sec-WebSocket-Protocol") || "").split(",").map((part) => part.trim());
  return protocols[0] === "merdd-session" ? protocols[1] || "" : "";
}

function base64UrlEncode(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_");
}

function base64UrlDecode(value) {
  const normalized = String(value || "").replace(/-/g, "+").replace(/_/g, "/");
  const padded = normalized + "=".repeat((4 - normalized.length % 4) % 4);
  const binary = atob(padded);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

async function sessionKey(env) {
  const secret = env.MERDD_SESSION_SECRET;
  if (typeof secret !== "string" || secret.length < 32) throw new Error("session_secret_unavailable");
  return crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]);
}

async function issueSessionToken(env, user = null, administrator = false) {
  const issuedAt = Math.floor(Date.now() / 1000);
  const claims = { iss: SESSION_ISSUER, aud: "merdd-labs-app", iat: issuedAt, exp: issuedAt + (administrator ? 10 * 60 : SESSION_TTL_SECONDS) };
  if (user && Number.isInteger(user.credentialVersion)) claims.cv = user.credentialVersion;
  if (user && typeof user.id === "string") claims.sub = user.id;
  if (administrator) claims.admin = true;
  const payload = base64UrlEncode(new TextEncoder().encode(JSON.stringify(claims)));
  const signature = await crypto.subtle.sign("HMAC", await sessionKey(env), new TextEncoder().encode(payload));
  return { token: payload + "." + base64UrlEncode(new Uint8Array(signature)), expiresAt: claims.exp };
}

async function verifySessionToken(token, env) {
  try {
    if (typeof token !== "string" || token.length > 2048) return null;
    const parts = token.split(".");
    if (parts.length !== 2) return null;
    const payloadBytes = base64UrlDecode(parts[0]);
    const claims = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(payloadBytes));
    const now = Math.floor(Date.now() / 1000);
    if (!claims || claims.iss !== SESSION_ISSUER || claims.aud !== "merdd-labs-app" || !Number.isInteger(claims.exp) || claims.exp <= now || !Number.isInteger(claims.iat) || claims.iat > now + 60) return null;
    const valid = await crypto.subtle.verify("HMAC", await sessionKey(env), base64UrlDecode(parts[1]), new TextEncoder().encode(parts[0]));
    return valid ? claims : null;
  } catch {
    return null;
  }
}

async function hashClientIp(request, env) {
  // The raw platform-provided IP is read only transiently and is never forwarded or stored.
  // A keyed hash (HMAC with the session secret) cannot be reversed by trying every possible IPv4 address.
  const rawIp = request.headers.get("CF-Connecting-IP") || "unknown";
  const signature = await crypto.subtle.sign("HMAC", await sessionKey(env), new TextEncoder().encode("ip-hash-v1:" + rawIp));
  return Array.from(new Uint8Array(signature), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

function withCorsAndSecurity(response, origin) {
  // A 101 response carries a live WebSocket and must be returned without reconstruction.
  if (response.status === 101) return response;
  const headers = securityHeaders(new Headers(response.headers));
  if (origin) {
    headers.set("Access-Control-Allow-Origin", origin);
    headers.set("Access-Control-Expose-Headers", "Retry-After");
    headers.set("Vary", "Origin");
  }
  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  });
}

function roomStub(env) {
  const id = env.MERDD_ROOM.idFromName("merdd-lab-shared-room");
  return env.MERDD_ROOM.get(id);
}
async function roomRequest(env, path, init = {}) {
  return roomStub(env).fetch("https://room.internal" + path, init);
}

async function currentUser(env, token) {
  const claims = await verifySessionToken(token, env);
  if (!claims || typeof claims.sub !== "string") return null;
  try {
    const response = await roomRequest(env, "/internal/identity/by-id?id=" + encodeURIComponent(claims.sub));
    if (!response.ok) return null;
    const payload = await response.json();
    if (!payload.user || payload.user.state !== "ACTIVE") return null;
    // Reject tokens minted before a server-side credential rotation.
    if (!Number.isInteger(claims.cv) || claims.cv !== payload.user.credentialVersion) return null;
    return payload.user;
  } catch {
    return null;
  }
}

async function currentAdminUser(env, token) {
  const claims = await verifySessionToken(token, env);
  if (!claims || claims.admin !== true || typeof claims.sub !== "string") return null;
  const user = await currentUser(env, token);
  return user && user.role === "ADMINISTRATOR" ? user : null;
}

function containsResearchDeletion(value, depth = 0) {
  if (!value || typeof value !== "object" || depth > 32) return false;
  if (!Array.isArray(value) && value.kind === "research" && value.deleted === true) return true;
  const values = Array.isArray(value) ? value : Object.values(value);
  return values.some((item) => containsResearchDeletion(item, depth + 1));
}

function identityHeaders(user) {
  return {
    "X-Merdd-User-Id": user.id,
    "X-Merdd-User-Role": user.role,
    "X-Merdd-User-Display-Name": encodeURIComponent(String(user.displayName || "")),
  };
}


export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const decision = originDecision(request, env);
    if (!decision.ok) return jsonResponse({ error: "origin_not_allowed" }, 403);

    if (request.method === "OPTIONS") {
      if (!decision.allowOrigin || !["/api/health", "/api/access", "/api/session", "/api/records", "/api/records/batch", "/api/live", "/api/access/session", "/api/auth/google", "/api/auth/password", "/api/admin/authenticate", "/api/admin/enroll-password", "/api/admin/users", "/api/admin/audit", "/api/admin/blocked", "/api/admin/avatar", "/api/admin/block-email", "/api/auth/recovery-challenge", "/api/auth/reset-password"].includes(url.pathname)) {
        return jsonResponse({ error: "origin_not_allowed" }, 403);
      }
      const headers = securityHeaders(new Headers({
        "Access-Control-Allow-Origin": decision.allowOrigin,
        "Access-Control-Allow-Methods": ALLOWED_METHODS,
        "Access-Control-Allow-Headers": ALLOWED_HEADERS,
        "Access-Control-Max-Age": "600",
        "Vary": "Origin",
      }));
      return new Response(null, { status: 204, headers });
    }

    if (url.pathname === "/api/health") {
      if (request.method !== "GET") return jsonResponse({ error: "method_not_allowed" }, 405, decision.allowOrigin, { Allow: "GET, OPTIONS" });
      return jsonResponse({ ok: true, service: "merdd-lab-sync" }, 200, decision.allowOrigin);
    }

    if (url.pathname === "/api/access") {
      if (request.method !== "POST") return jsonResponse({ error: "method_not_allowed" }, 405, decision.allowOrigin, { Allow: "POST, OPTIONS" });
      if (typeof env.MERDD_PUBLISH_CODE !== "string" || env.MERDD_PUBLISH_CODE.length === 0 || typeof env.MERDD_SESSION_SECRET !== "string" || env.MERDD_SESSION_SECRET.length < 32) {
        return jsonResponse({ error: "access_unavailable" }, 503, decision.allowOrigin);
      }
      if (!isJsonRequest(request)) return jsonResponse({ error: "unsupported_media_type" }, 415, decision.allowOrigin);
      let body;
      let ipHash;
      try {
        body = await readBoundedBody(request, 2048);
        ipHash = await hashClientIp(request, env);
      } catch (error) {
        if (error instanceof HttpError) return jsonResponse({ error: error.code }, error.status, decision.allowOrigin);
        return jsonResponse({ error: "bad_request" }, 400, decision.allowOrigin);
      }
      let payload;
      try { payload = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(body)); }
      catch { return jsonResponse({ error: "bad_request" }, 400, decision.allowOrigin); }
      const code = payload && typeof payload.code === "string" && payload.code.length <= 128 ? payload.code : "";
      const valid = constantTimeEqual(code, env.MERDD_PUBLISH_CODE);
      try {
        const limitResponse = await roomStub(env).fetch("https://room.internal/api/access-attempt", {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Merdd-Client-IP-Hash": ipHash },
          body: JSON.stringify({ valid }),
        });
        if (limitResponse.status === 429) return jsonResponse({ error: "rate_limited" }, 429, decision.allowOrigin, { "Retry-After": limitResponse.headers.get("Retry-After") || "900" });
        if (!limitResponse.ok) return jsonResponse({ error: "backend_unavailable" }, 503, decision.allowOrigin);
      } catch {
        return jsonResponse({ error: "backend_unavailable" }, 503, decision.allowOrigin);
      }
      if (!valid) return jsonResponse({ error: "unauthorized" }, 401, decision.allowOrigin, { "WWW-Authenticate": "Bearer" });
      try {
        return jsonResponse({ ok: true, ...await issueSessionToken(env) }, 200, decision.allowOrigin);
      } catch {
        return jsonResponse({ error: "access_unavailable" }, 503, decision.allowOrigin);
      }
    }

    if (url.pathname === "/api/access/session") {
      if (request.method !== "GET") return jsonResponse({ error: "method_not_allowed" }, 405, decision.allowOrigin, { Allow: "GET, OPTIONS" });
      const claims = await verifySessionToken(bearerToken(request.headers.get("Authorization")), env);
      if (!claims || claims.sub) return jsonResponse({ error: "unauthorized" }, 401, decision.allowOrigin, { "WWW-Authenticate": "Bearer" });
      return jsonResponse({ ok: true, expiresAt: claims.exp }, 200, decision.allowOrigin);
    }

    if (url.pathname === "/api/auth/google") {
      if (request.method !== "POST") return jsonResponse({ error: "method_not_allowed" }, 405, decision.allowOrigin, { Allow: "POST, OPTIONS" });
      if (!isJsonRequest(request)) return jsonResponse({ error: "unsupported_media_type" }, 415, decision.allowOrigin);
      let authStage = "read_request";
      try {
        const bytes = await readBoundedBody(request, 12 * 1024);
        const body = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(bytes));
        authStage = "verify_google_identity";
        const identity = await verifyGoogleIdToken(body.idToken, env, body.nonce);
        if (!body.displayName || !body.avatarId) {
          authStage = "lookup_existing_account";
          const existingResponse = await roomRequest(env, "/internal/identity/by-sub?sub=" + encodeURIComponent(identity.googleSub));
          if (existingResponse.ok) {
            const existingPayload = await existingResponse.json();
            const session = await issueSessionToken(env, existingPayload.user);
            return jsonResponse({ ok: true, user: existingPayload.user, token: session.token, expiresAt: session.expiresAt, existing: true }, 200, decision.allowOrigin);
          }
          if (existingResponse.status === 403) {
            const denied = await existingResponse.json();
            return jsonResponse({ error: denied.error || "account_banned" }, 403, decision.allowOrigin);
          }
          const ownerEmail = typeof env.MERDD_OWNER_EMAIL === "string" ? env.MERDD_OWNER_EMAIL.trim().toLowerCase() : "";
          return jsonResponse({
            error: "registration_required",
            email: identity.email,
            requiresAdministratorVerification: !!ownerEmail && identity.email === ownerEmail
          }, 428, decision.allowOrigin);
        }
        if (!validateAccountPassword(body.accountPassword) || body.accountPassword !== body.accountPasswordConfirm) {
          return jsonResponse({ error: "invalid_account_password" }, 400, decision.allowOrigin);
        }
        authStage = "hash_account_password";
        const accountPasswordCredential = await hashAccountPassword(body.accountPassword);
        let adminPasswordCredential = null;
        if (identity.email === (typeof env.MERDD_OWNER_EMAIL === "string" ? env.MERDD_OWNER_EMAIL.trim().toLowerCase() : "")) {
          if (!validateAccountPassword(body.adminPassword) || body.adminPassword !== body.adminPasswordConfirm || body.adminPassword === body.accountPassword) {
            return jsonResponse({ error: "invalid_administrator_password" }, 400, decision.allowOrigin);
          }
          authStage = "hash_administrator_password";
          adminPasswordCredential = await hashAccountPassword(body.adminPassword);
        }
        authStage = "register_account_storage";
        const registerResponse = await roomRequest(env, "/internal/identity/register", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            identity, displayName: body.displayName, avatarId: body.avatarId,
            bootstrapCode: body.bootstrapCode, accountPasswordCredential, adminPasswordCredential
          })
        });
        const registered = await registerResponse.json();
        if (!registerResponse.ok) return jsonResponse({ error: registered.error || "registration_failed" }, registerResponse.status, decision.allowOrigin);
        authStage = "create_session";
        const session = await issueSessionToken(env, registered.user);
        return jsonResponse({ ok: true, user: registered.user, token: session.token, expiresAt: session.expiresAt, existing: !!registered.existing }, 200, decision.allowOrigin);
      } catch (error) {
        if (error instanceof IdentityError) return jsonResponse({ error: error.code }, error.status, decision.allowOrigin);
        if (error instanceof HttpError) return jsonResponse({ error: error.code }, error.status, decision.allowOrigin);
        const diagnostic = error && typeof error.authDiagnostic === "string" ? error.authDiagnostic : authStage;
        console.error("merdd_auth_google_failure", {
          stage: diagnostic,
          errorName: error && error.name ? String(error.name).slice(0, 64) : "UnknownError",
          causeMessage: error && typeof error.authCauseMessage === "string" ? error.authCauseMessage : undefined,
          causeCode: error && typeof error.authCauseCode === "string" ? error.authCauseCode : undefined
        });
        return jsonResponse({ error: "authentication_unavailable", stage: diagnostic }, 503, decision.allowOrigin);
      }
    }

    if (url.pathname === "/api/auth/recovery-challenge") {
      if (request.method !== "POST") return jsonResponse({ error: "method_not_allowed" }, 405, decision.allowOrigin, { Allow: "POST, OPTIONS" });
      if (!isJsonRequest(request)) return jsonResponse({ error: "unsupported_media_type" }, 415, decision.allowOrigin);
      try {
        const body = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(await readBoundedBody(request, 2048)));
        const email = typeof body.email === "string" ? body.email.trim().toLowerCase() : "";
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return jsonResponse({ error: "invalid_request" }, 400, decision.allowOrigin);
        const nonce = base64UrlEncode(crypto.getRandomValues(new Uint8Array(32)));
        const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(nonce));
        const nonceHash = base64UrlEncode(new Uint8Array(digest));
        const ipHash = await hashClientIp(request, env);
        const response = await roomRequest(env, "/internal/identity/recovery-challenge", {
          method: "POST", headers: { "Content-Type": "application/json", "X-Merdd-Client-IP-Hash": ipHash },
          body: JSON.stringify({ email, nonceHash })
        });
        if (!response.ok) return jsonResponse({ error: response.status === 429 ? "rate_limited" : "recovery_unavailable" }, response.status, decision.allowOrigin,
          response.headers.get("Retry-After") ? { "Retry-After": response.headers.get("Retry-After") } : {});
        // Identical response for known and unknown addresses prevents account enumeration.
        return jsonResponse({ ok: true, nonce, expiresIn: 600 }, 200, decision.allowOrigin);
      } catch (error) {
        if (error instanceof HttpError) return jsonResponse({ error: error.code }, error.status, decision.allowOrigin);
        return jsonResponse({ error: "recovery_unavailable" }, 503, decision.allowOrigin);
      }
    }

    if (url.pathname === "/api/auth/reset-password") {
      if (request.method !== "POST") return jsonResponse({ error: "method_not_allowed" }, 405, decision.allowOrigin, { Allow: "POST, OPTIONS" });
      if (!isJsonRequest(request)) return jsonResponse({ error: "unsupported_media_type" }, 415, decision.allowOrigin);
      try {
        const body = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(await readBoundedBody(request, 12 * 1024)));
        if (!validateAccountPassword(body.newPassword) || body.newPassword !== body.confirmPassword
          || !["ACCOUNT", "ADMINISTRATOR"].includes(body.credentialType)
          || typeof body.nonce !== "string" || body.nonce.length < 32 || body.nonce.length > 128
          || typeof body.idToken !== "string") return jsonResponse({ error: "invalid_recovery_request" }, 400, decision.allowOrigin);
        const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(body.nonce));
        const nonceHash = base64UrlEncode(new Uint8Array(digest));
        const identity = await verifyGoogleIdToken(body.idToken, env, body.nonce);
        const ipHash = await hashClientIp(request, env);
        const response = await roomRequest(env, "/internal/identity/reset-password", {
          method: "POST", headers: { "Content-Type": "application/json", "X-Merdd-Client-IP-Hash": ipHash },
          body: JSON.stringify({
            nonceHash, identity: { googleSub: identity.googleSub, email: identity.email },
            credentialType: body.credentialType, newPassword: body.newPassword,
            currentAccountPassword: body.currentAccountPassword || ""
          })
        });
        const result = await response.json();
        if (!response.ok) return jsonResponse({ error: result.error || "password_reset_failed" }, response.status, decision.allowOrigin,
          response.headers.get("Retry-After") ? { "Retry-After": response.headers.get("Retry-After") } : {});
        // A successful reset deliberately does not issue a session. The user must sign in again.
        return jsonResponse({ ok: true, sessionsRevoked: true }, 200, decision.allowOrigin);
      } catch (error) {
        if (error instanceof IdentityError) return jsonResponse({ error: "google_identity_verification_failed" }, error.status, decision.allowOrigin);
        if (error instanceof HttpError) return jsonResponse({ error: error.code }, error.status, decision.allowOrigin);
        return jsonResponse({ error: "password_reset_failed" }, 503, decision.allowOrigin);
      }
    }

    if (url.pathname === "/api/auth/password") {
      if (request.method !== "POST") return jsonResponse({ error: "method_not_allowed" }, 405, decision.allowOrigin, { Allow: "POST, OPTIONS" });
      if (!isJsonRequest(request)) return jsonResponse({ error: "unsupported_media_type" }, 415, decision.allowOrigin);
      try {
        const body = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(await readBoundedBody(request, 4096)));
        if (typeof body.email !== "string" || body.email.length > 254 || typeof body.password !== "string" || body.password.length > 128) return jsonResponse({ error: "invalid_credentials" }, 401, decision.allowOrigin);
        const ipHash = await hashClientIp(request, env);
        const response = await roomRequest(env, "/internal/identity/password-login", {
          method: "POST", headers: { "Content-Type": "application/json", "X-Merdd-Client-IP-Hash": ipHash },
          body: JSON.stringify({ email: body.email, password: body.password })
        });
        const result = await response.json();
        if (!response.ok) return jsonResponse({ error: result.error || "invalid_credentials" }, response.status, decision.allowOrigin,
          response.headers.get("Retry-After") ? { "Retry-After": response.headers.get("Retry-After") } : {});
        const session = await issueSessionToken(env, result.user);
        return jsonResponse({ ok: true, user: result.user, token: session.token, expiresAt: session.expiresAt }, 200, decision.allowOrigin);
      } catch (error) {
        if (error instanceof HttpError) return jsonResponse({ error: error.code }, error.status, decision.allowOrigin);
        return jsonResponse({ error: "authentication_unavailable" }, 503, decision.allowOrigin);
      }
    }

    if (url.pathname === "/api/admin/enroll-password") {
      if (request.method !== "POST") return jsonResponse({ error: "method_not_allowed" }, 405, decision.allowOrigin, { Allow: "POST, OPTIONS" });
      if (!isJsonRequest(request)) return jsonResponse({ error: "unsupported_media_type" }, 415, decision.allowOrigin);
      const user = await currentUser(env, bearerToken(request.headers.get("Authorization")));
      if (!user || user.role !== "ADMINISTRATOR") return jsonResponse({ error: "administrator_required" }, 403, decision.allowOrigin);
      try {
        const body = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(await readBoundedBody(request, 4096)));
        if (!validateAccountPassword(body.accountPassword) || !validateAccountPassword(body.adminPassword) || body.accountPassword === body.adminPassword) {
          return jsonResponse({ error: "invalid_administrator_password" }, 400, decision.allowOrigin);
        }
        const credential = await hashAccountPassword(body.adminPassword);
        const ipHash = await hashClientIp(request, env);
        const response = await roomRequest(env, "/internal/identity/enroll-admin-password", {
          method: "POST", headers: { "Content-Type": "application/json", "X-Merdd-Client-IP-Hash": ipHash },
          body: JSON.stringify({ userId: user.id, accountPassword: body.accountPassword, adminPasswordCredential: credential })
        });
        const result = await response.json();
        if (!response.ok) return jsonResponse({ error: result.error || "administrator_password_enrollment_failed" }, response.status, decision.allowOrigin,
          response.headers.get("Retry-After") ? { "Retry-After": response.headers.get("Retry-After") } : {});
        return jsonResponse({ ok: true }, 200, decision.allowOrigin);
      } catch (error) {
        if (error instanceof HttpError) return jsonResponse({ error: error.code }, error.status, decision.allowOrigin);
        return jsonResponse({ error: "administrator_password_enrollment_failed" }, 503, decision.allowOrigin);
      }
    }

    if (url.pathname === "/api/admin/authenticate") {
      if (request.method !== "POST") return jsonResponse({ error: "method_not_allowed" }, 405, decision.allowOrigin, { Allow: "POST, OPTIONS" });
      if (!isJsonRequest(request)) return jsonResponse({ error: "unsupported_media_type" }, 415, decision.allowOrigin);
      const token = bearerToken(request.headers.get("Authorization"));
      const user = await currentUser(env, token);
      if (!user || user.role !== "ADMINISTRATOR") return jsonResponse({ error: "administrator_required" }, 403, decision.allowOrigin);
      try {
        const body = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(await readBoundedBody(request, 2048)));
        if (typeof body.password !== "string" || body.password.length > 128) return jsonResponse({ error: "invalid_credentials" }, 401, decision.allowOrigin);
        const ipHash = await hashClientIp(request, env);
        const response = await roomRequest(env, "/internal/identity/verify-admin-password", {
          method: "POST", headers: { "Content-Type": "application/json", "X-Merdd-Client-IP-Hash": ipHash },
          body: JSON.stringify({ userId: user.id, password: body.password })
        });
        if (!response.ok) return jsonResponse({ error: response.status === 429 ? "rate_limited" : "invalid_credentials" }, response.status, decision.allowOrigin,
          response.headers.get("Retry-After") ? { "Retry-After": response.headers.get("Retry-After") } : {});
        const adminSession = await issueSessionToken(env, user, true);
        return jsonResponse({ ok: true, token: adminSession.token, expiresAt: adminSession.expiresAt }, 200, decision.allowOrigin);
      } catch (error) {
        if (error instanceof HttpError) return jsonResponse({ error: error.code }, error.status, decision.allowOrigin);
        return jsonResponse({ error: "authentication_unavailable" }, 503, decision.allowOrigin);
      }
    }

    if (url.pathname === "/api/session") {
      if (request.method !== "GET") return jsonResponse({ error: "method_not_allowed" }, 405, decision.allowOrigin, { Allow: "GET, OPTIONS" });
      const user = await currentUser(env, bearerToken(request.headers.get("Authorization")));
      if (!user) return jsonResponse({ error: "unauthorized" }, 401, decision.allowOrigin, { "WWW-Authenticate": "Bearer" });
      const claims = await verifySessionToken(bearerToken(request.headers.get("Authorization")), env);
      return jsonResponse({ ok: true, user, expiresAt: claims.exp }, 200, decision.allowOrigin);
    }

    if (url.pathname === "/api/admin/avatar") {
      if (request.method !== "POST") return jsonResponse({ error:"method_not_allowed" },405,decision.allowOrigin,{Allow:"POST, OPTIONS"});
      const actor = await currentAdminUser(env,bearerToken(request.headers.get("Authorization")));
      if (!actor || actor.role !== "ADMINISTRATOR") return jsonResponse({error:"administrator_required"},403,decision.allowOrigin);
      try {
        const bytes = await readBoundedBody(request,600 * 1024);
        const payload = JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes));
        const response = await roomRequest(env,"/internal/identity/avatar",{
          method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({actorUserId:actor.id,avatarData:payload.avatarData})
        });
        return withCorsAndSecurity(response,decision.allowOrigin);
      } catch {
        return jsonResponse({error:"invalid_avatar_image"},400,decision.allowOrigin);
      }
    }

    if (url.pathname === "/api/admin/block-email") {
      if (request.method !== "POST") return jsonResponse({error:"method_not_allowed"},405,decision.allowOrigin,{Allow:"POST, OPTIONS"});
      const actor = await currentAdminUser(env,bearerToken(request.headers.get("Authorization")));
      if (!actor || actor.role !== "ADMINISTRATOR") return jsonResponse({error:"administrator_required"},403,decision.allowOrigin);
      try {
        const bytes = await readBoundedBody(request,4096);
        const payload = JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes));
        const response = await roomRequest(env,"/internal/identity/block-email",{
          method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({actorUserId:actor.id,email:payload.email,reason:payload.reason})
        });
        return withCorsAndSecurity(response,decision.allowOrigin);
      } catch {
        return jsonResponse({error:"invalid_request"},400,decision.allowOrigin);
      }
    }

    if (url.pathname === "/api/admin/blocked") {
      if (request.method !== "GET") return jsonResponse({error:"method_not_allowed"},405,decision.allowOrigin,{Allow:"GET, OPTIONS"});
      const actor = await currentAdminUser(env,bearerToken(request.headers.get("Authorization")));
      if (!actor || actor.role !== "ADMINISTRATOR") return jsonResponse({error:"administrator_required"},403,decision.allowOrigin);
      const response = await roomRequest(env,"/internal/identity/blocked");
      return withCorsAndSecurity(response,decision.allowOrigin);
    }

    if (url.pathname === "/api/admin/users" || url.pathname === "/api/admin/audit") {
      if (request.method !== "GET" && request.method !== "POST") return jsonResponse({ error: "method_not_allowed" }, 405, decision.allowOrigin, { Allow: "GET, POST, OPTIONS" });
      const actor = await currentAdminUser(env, bearerToken(request.headers.get("Authorization")));
      if (!actor || actor.role !== "ADMINISTRATOR") return jsonResponse({ error: "administrator_required" }, 403, decision.allowOrigin);
      try {
        if (url.pathname === "/api/admin/audit") {
          if (request.method !== "GET") return jsonResponse({ error: "method_not_allowed" }, 405, decision.allowOrigin);
          const response = await roomRequest(env, "/internal/identity/audit");
          return withCorsAndSecurity(response, decision.allowOrigin);
        }
        if (request.method === "GET") {
          const response = await roomRequest(env, "/internal/identity/list");
          return withCorsAndSecurity(response, decision.allowOrigin);
        }
        const body = await readBoundedBody(request, 8192);
        const payload = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(body));
        const response = await roomRequest(env, "/internal/identity/admin", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ...payload, actorUserId: actor.id })
        });
        return withCorsAndSecurity(response, decision.allowOrigin);
      } catch {
        return jsonResponse({ error: "identity_store_unavailable" }, 503, decision.allowOrigin);
      }
    }

    if (url.pathname === "/api/records" || url.pathname === "/api/records/batch") {
      const isBatch = url.pathname === "/api/records/batch";
      if (request.method === "GET" && !isBatch) {
        const user = await currentUser(env, bearerToken(request.headers.get("Authorization")));
        if (!user) return jsonResponse({ error: "unauthorized" }, 401, decision.allowOrigin, { "WWW-Authenticate": "Bearer" });
        try {
          const response = await roomStub(env).fetch("https://room.internal/api/records", { method: "GET", headers: identityHeaders(user) });
          return withCorsAndSecurity(response, decision.allowOrigin);
        } catch {
          return jsonResponse({ error: "backend_unavailable" }, 503, decision.allowOrigin);
        }
      }
      if (request.method !== "POST") return jsonResponse({ error: "method_not_allowed" }, 405, decision.allowOrigin, { Allow: isBatch ? "POST, OPTIONS" : "GET, POST, OPTIONS" });
      // The code itself never leaves the access endpoint; every read/write requires a signed session.
      const token = bearerToken(request.headers.get("Authorization"));
      let user = await currentUser(env, token);
      if (!user) return jsonResponse({ error: "unauthorized" }, 401, decision.allowOrigin, { "WWW-Authenticate": "Bearer" });
      if (!isJsonRequest(request)) return jsonResponse({ error: "unsupported_media_type" }, 415, decision.allowOrigin);

      let body;
      let ipHash;
      try {
        body = await readBoundedBody(request, isBatch ? MAX_BATCH_REQUEST_BYTES : MAX_REQUEST_BYTES);
        ipHash = await hashClientIp(request, env);
      } catch (error) {
        if (error instanceof HttpError) return jsonResponse({ error: error.code }, error.status, decision.allowOrigin);
        return jsonResponse({ error: "bad_request" }, 400, decision.allowOrigin);
      }

      let parsedBody = null;
      try { parsedBody = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(body)); } catch { /* The Durable Object returns the canonical malformed-body error. */ }
      if (containsResearchDeletion(parsedBody)) {
        const administrator = await currentAdminUser(env, token);
        if (!administrator) return jsonResponse({ error: "administrator_required" }, 403, decision.allowOrigin);
        user = administrator;
      }

      try {
        const response = await roomStub(env).fetch("https://room.internal" + url.pathname, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Merdd-Client-IP-Hash": ipHash,
            ...identityHeaders(user),
          },
          body,
        });
        return withCorsAndSecurity(response, decision.allowOrigin);
      } catch {
        return jsonResponse({ error: "backend_unavailable" }, 503, decision.allowOrigin);
      }
    }

    if (url.pathname === "/api/live") {
      if (request.method !== "GET") return jsonResponse({ error: "method_not_allowed" }, 405, decision.allowOrigin, { Allow: "GET, OPTIONS" });
      if (!decision.allowOrigin || request.headers.get("Upgrade")?.toLowerCase() !== "websocket") {
        return jsonResponse({ error: "websocket_required" }, 426, decision.allowOrigin);
      }
      const liveUser = await currentUser(env, sessionTokenFromSocket(request));
      if (!liveUser) return jsonResponse({ error: "unauthorized" }, 401, decision.allowOrigin, { "WWW-Authenticate": "Bearer" });
      try {
        const response = await roomStub(env).fetch(request);
        if (response.status === 101) return response;
        return withCorsAndSecurity(response, decision.allowOrigin);
      } catch {
        return jsonResponse({ error: "backend_unavailable" }, 503, decision.allowOrigin);
      }
    }

    return jsonResponse({ error: "not_found" }, 404, decision.allowOrigin);
  },
};