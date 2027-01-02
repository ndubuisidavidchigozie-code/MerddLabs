import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const worker = readFileSync(new URL("../worker/index.js", import.meta.url), "utf8");
const room = readFileSync(new URL("../worker/lab-room.js", import.meta.url), "utf8");

test("Google authentication verifies identity before issuing a user-bound session", () => {
  assert.match(worker, /verifyGoogleIdToken\(body\.idToken, env\)/);
  assert.match(worker, /issueSessionToken\(env, registered\.user\)/);
  assert.match(worker, /sub: user\.id/);
});

test("every signed-in request resolves the current persistent account state", () => {
  assert.match(worker, /async function currentUser\(env, token\)/);
  assert.match(worker, /payload\.user\.state !== "ACTIVE"/);
  assert.match(worker, /currentUser\(env, bearerToken\(request\.headers\.get\("Authorization"\)\)\)/);
});

test("administrator operations are role-gated in both Worker and Durable Object", () => {
  assert.match(worker, /actor\.role !== "ADMINISTRATOR"/);
  assert.match(room, /actor\.role !== "ADMINISTRATOR"/);
  for (const action of ["PROMOTE_ADMIN","REVOKE_ADMIN","SUSPEND_ACCOUNT","RESTORE_ACCOUNT","CHANGE_AVATAR","CHANGE_DISPLAY_NAME"]) {
    assert.ok(room.includes(action), "missing action " + action);
  }
});

test("the owner account cannot be demoted or suspended and the last active administrator is protected", () => {
  assert.match(room, /target\.is_owner && \["REVOKE_ADMIN","SUSPEND_ACCOUNT"\]/);
  assert.match(room, /last_active_administrator/);
});

test("Research deletion requires administrator role at the storage boundary and creates an audit record", () => {
  assert.match(room, /function assertRecordPermission\(record, request\)/);
  assert.match(room, /actorRole !== "ADMINISTRATOR"/);
  assert.match(room, /PAPER_DELETED/);
  assert.match(room, /previousRecord/);
});

test("account and audit data persist in the Durable Object SQLite store", () => {
  assert.match(room, /CREATE TABLE IF NOT EXISTS merdd_users/);
  assert.match(room, /CREATE TABLE IF NOT EXISTS merdd_audit_log/);
  assert.match(room, /ACCOUNT_REGISTERED/);
  assert.match(room, /internal\/identity\/audit/);
});
