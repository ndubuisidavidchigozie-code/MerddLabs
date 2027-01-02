// Server-side Merdd password credentials.
// New credentials use scrypt with a unique random salt. Passwords are never persisted in plaintext.
// The verifier retains bounded support for legacy PBKDF2 credentials.
import { pbkdf2, scrypt } from "node:crypto";

export const PASSWORD_MIN_LENGTH = 12;
export const PASSWORD_MAX_LENGTH = 128;
const SALT_BYTES = 16;
const HASH_BYTES = 32;

// scrypt parameters: N=2^15, r=8, p=1 (approximately 32 MiB working memory).
// maxmem is deliberately bounded to limit per-request memory consumption.
const SCRYPT_N = 32768;
const SCRYPT_R = 8;
const SCRYPT_P = 1;
const SCRYPT_MAXMEM = 64 * 1024 * 1024;
const LEGACY_PBKDF2_MAX_ITERATIONS = 100000;

function encodeBase64Url(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/=/g, "").replace(/\\+/g, "-").replace(/\\//g, "_");
}

function decodeBase64Url(value) {
  if (typeof value !== "string" || !/^[A-Za-z0-9_-]+$/.test(value)) return null;
  const normalized = value.replace(/-/g, "+").replace(/_/g, "/");
  const padded = normalized + "=".repeat((4 - normalized.length % 4) % 4);
  try {
    const binary = atob(padded);
    return Uint8Array.from(binary, (character) => character.charCodeAt(0));
  } catch {
    return null;
  }
}

export function validateAccountPassword(password) {
  return typeof password === "string"
    && password.length >= PASSWORD_MIN_LENGTH
    && password.length <= PASSWORD_MAX_LENGTH
    && !/[\\u0000-\\u001f\\u007f]/.test(password);
}

function deriveScrypt(password, salt) {
  return new Promise((resolve, reject) => {
    scrypt(password, salt, HASH_BYTES, {
      N: SCRYPT_N,
      r: SCRYPT_R,
      p: SCRYPT_P,
      maxmem: SCRYPT_MAXMEM
    }, (error, derivedKey) => {
      if (error) {
        reject(error);
        return;
      }
      resolve(new Uint8Array(derivedKey));
    });
  });
}

function deriveLegacyPbkdf2(password, salt, iterations) {
  return new Promise((resolve, reject) => {
    pbkdf2(password, salt, iterations, HASH_BYTES, "sha256", (error, derivedKey) => {
      if (error) {
        reject(error);
        return;
      }
      resolve(new Uint8Array(derivedKey));
    });
  });
}

function equalBytes(actual, expected) {
  if (actual.length !== expected.length) return false;
  let difference = 0;
  for (let index = 0; index < actual.length; index += 1) {
    difference |= actual[index] ^ expected[index];
  }
  return difference === 0;
}

export async function hashAccountPassword(password) {
  if (!validateAccountPassword(password)) {
    const error = new TypeError("invalid_password");
    error.authDiagnostic = "password_validation";
    throw error;
  }
  let stage = "secure_random_salt";
  try {
    const salt = crypto.getRandomValues(new Uint8Array(SALT_BYTES));
    stage = "scrypt_derive";
    const hash = await deriveScrypt(password, salt);
    stage = "credential_encoding";
    return {
      salt: encodeBase64Url(salt),
      hash: encodeBase64Url(hash),
      algorithm: "SCRYPT",
      cost: SCRYPT_N,
      blockSize: SCRYPT_R,
      parallelization: SCRYPT_P
    };
  } catch (cause) {
    const error = new Error("password_hash_operation_failed");
    error.name = cause && cause.name ? cause.name : "PasswordHashError";
    error.authDiagnostic = stage;
    if (cause && typeof cause.message === "string") {
      error.authCauseMessage = cause.message.slice(0, 160);
    }
    if (cause && typeof cause.code === "string") {
      error.authCauseCode = cause.code.slice(0, 64);
    }
    throw error;
  }
}

export async function verifyAccountPassword(password, credential) {
  if (!validateAccountPassword(password) || !credential) return false;
  const salt = decodeBase64Url(credential.salt);
  const expected = decodeBase64Url(credential.hash);
  if (!salt || salt.length !== SALT_BYTES || !expected || expected.length !== HASH_BYTES) return false;

  if (credential.algorithm === "SCRYPT") {
    // Accept only the exact server-selected work factors; never let stored data request
    // unbounded CPU or memory during authentication.
    if (credential.cost !== SCRYPT_N || credential.blockSize !== SCRYPT_R
      || credential.parallelization !== SCRYPT_P) return false;
    const actual = await deriveScrypt(password, salt);
    return equalBytes(actual, expected);
  }

  // Bounded legacy verification. The previous 310,000-iteration configuration could
  // not run on Workers (100,000 iteration ceiling), but preserve any valid lower-cost
  // legacy credentials without permitting attacker-controlled excessive work.
  if (credential.algorithm === "PBKDF2-SHA256") {
    const iterations = Number(credential.iterations);
    if (!Number.isInteger(iterations) || iterations < 1
      || iterations > LEGACY_PBKDF2_MAX_ITERATIONS) return false;
    const actual = await deriveLegacyPbkdf2(password, salt, iterations);
    return equalBytes(actual, expected);
  }

  return false;
}
