import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { createHmac } from "node:crypto";

import {
  ADMIN_SESSION_TTL_SECONDS,
  createSessionToken,
  passwordMatches,
  verifySessionToken,
} from "./session.ts";

const PASSWORD = "test-admin-password";

beforeEach(() => {
  process.env.ADMIN_DASHBOARD_PASSWORD = PASSWORD;
  delete process.env.ADMIN_SESSION_SECRET;
});

function signWith(payload, key) {
  return createHmac("sha256", key).update(payload).digest("base64url");
}

test("passwordMatches accepts the correct password", () => {
  assert.equal(passwordMatches(PASSWORD, PASSWORD), true);
});

test("passwordMatches rejects wrong, empty, and non-string values", () => {
  assert.equal(passwordMatches("wrong", PASSWORD), false);
  assert.equal(passwordMatches("", PASSWORD), false);
  assert.equal(passwordMatches(PASSWORD + "x", PASSWORD), false);
  assert.equal(passwordMatches(undefined, PASSWORD), false);
  assert.equal(passwordMatches(123, PASSWORD), false);
});

test("new session token verifies and does not contain the password", () => {
  const token = createSessionToken();
  assert.ok(token);
  assert.equal(token.split(".").length, 2);
  assert.equal(token.includes(PASSWORD), false);
  assert.equal(verifySessionToken(token), true);
});

test("token signed with ADMIN_SESSION_SECRET does not verify with the password fallback", () => {
  process.env.ADMIN_SESSION_SECRET = "separate-session-secret";
  const token = createSessionToken();
  assert.ok(token);
  assert.equal(verifySessionToken(token), true);

  delete process.env.ADMIN_SESSION_SECRET;
  assert.equal(verifySessionToken(token), false);
});

test("tampered tokens do not verify", () => {
  const token = createSessionToken();
  const [payload, signature] = token.split(".");

  const changedPayload = String(Number(payload) + 1);
  assert.equal(verifySessionToken(`${changedPayload}.${signature}`), false);

  const changedSignature = (signature[0] === "A" ? "B" : "A") + signature.slice(1);
  assert.equal(verifySessionToken(`${payload}.${changedSignature}`), false);

  assert.equal(verifySessionToken(token + "x"), false);
  assert.equal(verifySessionToken("not-a-token"), false);
  assert.equal(verifySessionToken(undefined), false);
});

test("expired token does not verify even with a valid signature", () => {
  const expired = String(Math.floor(Date.now() / 1000) - 60);
  const token = `${expired}.${signWith(expired, PASSWORD)}`;
  assert.equal(verifySessionToken(token), false);
});

test("token expiry is set to the session lifetime", () => {
  const token = createSessionToken();
  const expires = Number(token.split(".")[0]);
  const now = Math.floor(Date.now() / 1000);
  assert.ok(expires >= now + ADMIN_SESSION_TTL_SECONDS - 5);
  assert.ok(expires <= now + ADMIN_SESSION_TTL_SECONDS + 5);
});

test("a cookie value that contains the password does not verify", () => {
  assert.equal(verifySessionToken(PASSWORD), false);
  assert.equal(verifySessionToken(`${PASSWORD}.${signWith(PASSWORD, PASSWORD)}`), false);
});
