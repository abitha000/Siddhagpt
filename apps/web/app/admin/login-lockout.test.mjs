import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";

import {
  LOCKOUT_SECONDS,
  MAX_LOGIN_FAILURES,
  clearLoginFailures,
  loginLockRemaining,
  recordLoginFailure,
  resetLoginLockouts,
  resolveClientIp,
} from "./login-lockout.ts";

beforeEach(() => {
  resetLoginLockouts();
});

test("locks the IP after repeated failures and reports remaining time", () => {
  const now = 1_000_000;
  for (let i = 0; i < MAX_LOGIN_FAILURES - 1; i += 1) {
    assert.equal(recordLoginFailure("1.2.3.4", now), 0);
  }
  assert.equal(loginLockRemaining("1.2.3.4", now), 0);
  assert.equal(recordLoginFailure("1.2.3.4", now), LOCKOUT_SECONDS);
  assert.equal(loginLockRemaining("1.2.3.4", now), LOCKOUT_SECONDS);
  assert.equal(loginLockRemaining("1.2.3.4", now + 60_000), LOCKOUT_SECONDS - 60);
});

test("lockout ends after the lockout time and other IPs are not affected", () => {
  const now = 1_000_000;
  for (let i = 0; i < MAX_LOGIN_FAILURES; i += 1) recordLoginFailure("1.2.3.4", now);
  assert.equal(loginLockRemaining("5.6.7.8", now), 0);
  assert.equal(recordLoginFailure("5.6.7.8", now), 0);
  assert.equal(loginLockRemaining("1.2.3.4", now + LOCKOUT_SECONDS * 1000 + 1), 0);
});

test("clients without x-forwarded-for do not share the unknown bucket", () => {
  const headers = new Headers();
  assert.equal(resolveClientIp(headers, "203.0.113.1"), "203.0.113.1");
  assert.equal(resolveClientIp(headers, "203.0.113.2"), "203.0.113.2");
  assert.equal(resolveClientIp(headers), null);
  assert.equal(resolveClientIp(new Headers({ "x-forwarded-for": " , " }), "203.0.113.3"), "203.0.113.3");
  assert.equal(resolveClientIp(new Headers({ "x-forwarded-for": "9.9.9.9, 198.51.100.7" })), "198.51.100.7");

  for (let i = 0; i < MAX_LOGIN_FAILURES; i += 1) recordLoginFailure("203.0.113.1");
  assert.equal(loginLockRemaining("203.0.113.1"), LOCKOUT_SECONDS);
  assert.equal(loginLockRemaining("203.0.113.2"), 0);
  assert.equal(recordLoginFailure("203.0.113.2"), 0);
});

test("success clears failures and old failures expire", () => {
  const now = 1_000_000;
  for (let i = 0; i < MAX_LOGIN_FAILURES - 1; i += 1) recordLoginFailure("1.2.3.4", now);
  clearLoginFailures("1.2.3.4");
  assert.equal(recordLoginFailure("1.2.3.4", now), 0);
  assert.equal(loginLockRemaining("1.2.3.4", now), 0);
  assert.equal(recordLoginFailure("1.2.3.4", now + LOCKOUT_SECONDS * 1000 + 1), 0);
});
