// Server-side Merdd password credentials.
// Passwords are never persisted in plaintext. PBKDF2 is used with a unique random salt.
// Keep the iteration count versioned so credentials can be upgraded deliberately.
import { pbkdf2 } from "node:crypto";

export const PASSWORD_ITERATIONS = 310000;
export const PASSWORD_MIN_LENGTH = 12;
export const PASSWORD_MAX_LENGTH = 128;
const SALT_BYTES = 16;
const HASH_BYTES = 32;

function encodeBase64Url(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_");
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
    && !/[\u0000-\u001f\u007f]/.test(password);
}

// Use the Workers-supported Node.js crypto implementation for PBKDF2.
// The stored format remains PBKDF2-SHA256 with the existing parameters.
async function derive(password, salt, iterations) {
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

export async function hashAccountPassword(password) {
  if (!validateAccountPassword(password)) {
    const error = new TypeError("invalid_password");
    error.authDiagnostic = "password_validation";
    throw error;
  }
  let stage = "secure_random_salt";
  try {
    const salt = crypto.getRandomValues(new Uint8Array(SALT_BYTES));
    stage = "pbkdf2_sha256_derive";
    const hash = await derive(password, salt, PASSWORD_ITERATIONS);
    stage = "credential_encoding";
    return {
      salt: encodeBase64Url(salt),
      hash: encodeBase64Url(hash),
      iterations: PASSWORD_ITERATIONS,
      algorithm: "PBKDF2-SHA256"
    };
  } catch (cause) {
    const error = new Error("password_hash_operation_failed");
    error.name = cause && cause.name ? cause.name : "PasswordHashError";
    error.authDiagnostic = stage;
    // Keep diagnostics limited to runtime crypto errors; never log password or salt data.
    if (cause && cause.name === "NotSupportedError" && typeof cause.message === "string") {
      error.authCauseMessage = cause.message.slice(0, 160);
    }
    if (cause && typeof cause.code === "string") {
      error.authCauseCode = cause.code.slice(0, 64);
    }
    throw error;
  }
}

export async function verifyAccountPassword(password, credential) {
  if (!validateAccountPassword(password) || !credential || credential.algorithm !== "PBKDF2-SHA256") return false;
  const salt = decodeBase64Url(credential.salt);
  const expected = decodeBase64Url(credential.hash);
  const iterations = Number(credential.iterations);
  if (!salt || salt.length !== SALT_BYTES || !expected || expected.length !== HASH_BYTES
    || !Number.isInteger(iterations) || iterations < PASSWORD_ITERATIONS || iterations > 1000000) return false;
  const actual = await derive(password, salt, iterations);
  let difference = 0;
  for (let index = 0; index < HASH_BYTES; index += 1) difference |= actual[index] ^ expected[index];
  return difference === 0;
}
