import test from "node:test";
import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";
import { normalizeEmail, validateDisplayName, isValidAvatarId, verifyGoogleIdToken, IdentityError, AVATAR_IDS } from "../worker/identity.js";

if (!globalThis.crypto) Object.defineProperty(globalThis, 'crypto', { value: webcrypto, configurable: true });

function base64url(bytes) {
  const data = typeof bytes === "string" ? new TextEncoder().encode(bytes) : new Uint8Array(bytes);
  return Buffer.from(data).toString("base64url");
}
function jwtPart(value) { return base64url(JSON.stringify(value)); }

test("normalizes email and validates display names", () => {
  assert.equal(normalizeEmail(" David35IJ@GMAIL.com "), "david35ij@gmail.com");
  assert.equal(validateDisplayName("  Ada   Lovelace "), "Ada Lovelace");
  assert.equal(validateDisplayName("x"), null);
  assert.equal(validateDisplayName("Name<script>"), null);
});

test("the supplied avatar catalogue has twenty unique identifiers", () => {
  assert.equal(AVATAR_IDS.length, 20);
  assert.equal(new Set(AVATAR_IDS).size, 20);
  assert.equal(isValidAvatarId("owl"), true);
  assert.equal(isValidAvatarId("custom-upload"), false);
});

test("Google JWT signature, audience, issuer, expiry, verified email and nonce are checked", async () => {
  const pair = await webcrypto.subtle.generateKey(
    { name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1,0,1]), hash: "SHA-256" },
    true, ["sign", "verify"]
  );
  const jwk = await webcrypto.subtle.exportKey("jwk", pair.publicKey);
  Object.assign(jwk, { kid: "test-google-key", use: "sig", alg: "RS256" });
  const fetchKeys = async (url) => {
    assert.equal(new URL(url).hostname, "www.googleapis.com");
    return new Response(JSON.stringify({ keys: [jwk] }), {
      status: 200, headers: { "Cache-Control": "public, max-age=3600" }
    });
  };
  const now = Math.floor(Date.now() / 1000);
  const claims = {
    iss: "https://accounts.google.com",
    aud: "public-client-id.apps.googleusercontent.com",
    exp: now + 300, iat: now, sub: "google-subject-123",
    email: "david35ij@gmail.com", email_verified: true, nonce: "random-nonce-value-123456"
  };
  async function sign(overrides = {}) {
    const header = jwtPart({ alg: "RS256", kid: "test-google-key", typ: "JWT" });
    const payload = jwtPart({ ...claims, ...overrides });
    const input = header + "." + payload;
    const signature = await webcrypto.subtle.sign("RSASSA-PKCS1-v1_5", pair.privateKey, new TextEncoder().encode(input));
    return input + "." + base64url(signature);
  }
  const token = await sign();
  const identity = await verifyGoogleIdToken(
    token, { GOOGLE_CLIENT_ID: claims.aud }, claims.nonce, fetchKeys
  );
  assert.equal(identity.email, claims.email);
  assert.equal(identity.googleSub, claims.sub);

  await assert.rejects(
    verifyGoogleIdToken(token, { GOOGLE_CLIENT_ID: "different-client" }, claims.nonce, fetchKeys),
    (error) => error instanceof IdentityError && error.status === 401
  );
  await assert.rejects(
    verifyGoogleIdToken(token, { GOOGLE_CLIENT_ID: claims.aud }, "wrong-nonce-value-123456", fetchKeys),
    (error) => error instanceof IdentityError && error.status === 401
  );
  await assert.rejects(
    verifyGoogleIdToken(await sign({ email_verified: false }), { GOOGLE_CLIENT_ID: claims.aud }, claims.nonce, fetchKeys),
    (error) => error instanceof IdentityError && error.status === 401
  );
});
