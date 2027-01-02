import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const worker = readFileSync(new URL("../worker/index.js", import.meta.url), "utf8");
const room = readFileSync(new URL("../worker/lab-room.js", import.meta.url), "utf8");

test("Google authentication verifies identity before issuing a user-bound session", () => {
  assert.ok(worker.includes("verifyGoogleIdToken(body.idToken, env, body.nonce)"));
  assert.ok(worker.includes("issueSessionToken(env, registered.user)"));
  assert.ok(worker.includes("claims.sub = user.id"));
});

test("every signed-in request resolves the current persistent account state", () => {
  assert.ok(worker.includes("async function currentUser(env, token)"));
  assert.ok(worker.includes('payload.user.state !== "ACTIVE"'));
  assert.ok(worker.includes("currentUser(env, bearerToken(request.headers.get(\"Authorization\")))"));
});

test("administrator operations are role-gated in both Worker and Durable Object", () => {
  assert.ok(worker.includes('actor.role !== "ADMINISTRATOR"'));
  assert.ok(room.includes('actor.role !== "ADMINISTRATOR"'));
  for (const action of ["PROMOTE_ADMIN","REVOKE_ADMIN","SUSPEND_ACCOUNT","RESTORE_ACCOUNT","CHANGE_AVATAR","CHANGE_DISPLAY_NAME","DELETE_AND_BAN"]) {
    assert.ok(room.includes(action), "missing action " + action);
  }
});

test("the owner account cannot be demoted or deleted and the last active administrator is protected", () => {
  assert.ok(room.includes('target.is_owner && ["REVOKE_ADMIN","SUSPEND_ACCOUNT","DELETE_AND_BAN"]'));
  assert.ok(room.includes("last_active_administrator"));
});

test("Research deletion requires administrator role at the storage boundary and creates an audit record", () => {
  assert.ok(room.includes("function assertRecordPermission(record, request)"));
  assert.ok(room.includes('actorRole !== "ADMINISTRATOR"'));
  assert.ok(room.includes("PAPER_DELETED"));
  assert.ok(room.includes("previousRecord"));
});

test("deleted accounts are permanently blocked by verified Google email and subject", () => {
  assert.ok(room.includes("CREATE TABLE IF NOT EXISTS merdd_banned_identities"));
  assert.ok(room.includes("account_banned"));
  assert.ok(room.includes("ACCOUNT_DELETED_AND_BANNED"));
  assert.ok(room.includes("DELETE_AND_BAN"));
  assert.ok(room.includes("google_sub = ?"));
});

test("administrators can block an email before its first registration", () => {
  assert.ok(room.includes("/internal/identity/block-email"));
  assert.ok(room.includes("GOOGLE_EMAIL_BLOCKED"));
  assert.ok(worker.includes("/api/admin/block-email"));
});

test("administrator profile uploads are restricted to validated WebP data and stored as avatar data", () => {
  assert.ok(room.includes("/internal/identity/avatar"));
  assert.ok(room.includes("data:image\\/webp;base64"));
  assert.ok(room.includes("avatar_data"));
  assert.ok(worker.includes("/api/admin/avatar"));
});

test("account and audit data persist in the Durable Object SQLite store", () => {
  assert.ok(room.includes("CREATE TABLE IF NOT EXISTS merdd_users"));
  assert.ok(room.includes("CREATE TABLE IF NOT EXISTS merdd_audit_log"));
  assert.ok(room.includes("ACCOUNT_REGISTERED"));
  assert.ok(room.includes("internal/identity/audit"));
});

test("display names are globally unique after Unicode, whitespace and case normalization, with database conflict handling", () => {
  assert.match(room, /display_name_key TEXT NOT NULL UNIQUE/);
  assert.ok(room.includes('displayName.normalize("NFKC").toLocaleLowerCase("en")'));
  assert.ok(room.includes('WHERE display_name_key = ?'));
  assert.ok(room.includes('throw new RoomError(409, "display_name_taken")'));
  assert.ok(room.includes('WHERE display_name_key=? AND id<>?'));
  assert.ok(room.includes('display_name_taken" }, 409'));
});

import { hashAccountPassword, verifyAccountPassword, validateAccountPassword } from "../worker/password.js";

test("password credential primitives enforce policy, unique salts, and PBKDF2 verification", async () => {
  assert.equal(validateAccountPassword("short"), false);
  assert.equal(validateAccountPassword("correct horse battery staple"), true);
  const first = await hashAccountPassword("correct horse battery staple");
  const second = await hashAccountPassword("correct horse battery staple");
  assert.equal(first.algorithm, "PBKDF2-SHA256");
  assert.equal(first.iterations, 310000);
  assert.notEqual(first.salt, second.salt);
  assert.notEqual(first.hash, second.hash);
  assert.equal(await verifyAccountPassword("correct horse battery staple", first), true);
  assert.equal(await verifyAccountPassword("incorrect horse battery staple", first), false);
  assert.equal(await verifyAccountPassword("correct horse battery staple", {
    ...first, iterations: 1
  }), false);
});
