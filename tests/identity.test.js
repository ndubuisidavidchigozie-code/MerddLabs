import test from "node:test";
import assert from "node:assert/strict";
import { normalizeEmail, validateDisplayName, isValidAvatarId, verifyGoogleIdToken, IdentityError, AVATAR_IDS } from "../worker/identity.js";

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

test("Google token verifier accepts only matching, verified, unexpired identity", async () => {
  const claims = {
    aud: "public-client-id.apps.googleusercontent.com",
    iss: "https://accounts.google.com",
    exp: String(Math.floor(Date.now() / 1000) + 300),
    sub: "google-subject-123",
    email: "david35ij@gmail.com",
    email_verified: "true",
    name: "David"
  };
  const fakeFetch = async (url, init) => {
    assert.equal(new URL(url).hostname, "oauth2.googleapis.com");
    assert.equal(init.method, "GET");
    return new Response(JSON.stringify(claims), { status: 200 });
  };
  const identity = await verifyGoogleIdToken("x".repeat(150), { GOOGLE_CLIENT_ID: claims.aud }, fakeFetch);
  assert.equal(identity.email, "david35ij@gmail.com");
  assert.equal(identity.googleSub, claims.sub);
});

test("Google token verifier rejects wrong audience and unverified email", async () => {
  const base = {
    aud: "wrong-client",
    iss: "accounts.google.com",
    exp: String(Math.floor(Date.now() / 1000) + 300),
    sub: "google-subject-123",
    email: "david35ij@gmail.com",
    email_verified: "true"
  };
  const fetchClaims = (claims) => async () => new Response(JSON.stringify(claims), { status: 200 });
  await assert.rejects(
    verifyGoogleIdToken("x".repeat(150), { GOOGLE_CLIENT_ID: "expected-client" }, fetchClaims(base)),
    (error) => error instanceof IdentityError && error.status === 401
  );
  await assert.rejects(
    verifyGoogleIdToken("x".repeat(150), { GOOGLE_CLIENT_ID: "wrong-client" }, fetchClaims({ ...base, email_verified: "false" })),
    (error) => error instanceof IdentityError && error.status === 401
  );
});
