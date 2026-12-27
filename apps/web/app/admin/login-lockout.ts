export const MAX_LOGIN_FAILURES = 5;
export const LOCKOUT_SECONDS = 15 * 60;

type FailureRecord = { count: number; firstAt: number; lockedUntil: number };

const failures = new Map<string, FailureRecord>();

function currentRecord(ip: string, now: number): FailureRecord | null {
  const entry = failures.get(ip);
  if (!entry) return null;
  if (entry.lockedUntil > 0) {
    if (entry.lockedUntil > now) return entry;
    failures.delete(ip);
    return null;
  }
  if (now - entry.firstAt > LOCKOUT_SECONDS * 1000) {
    failures.delete(ip);
    return null;
  }
  return entry;
}

export function loginLockRemaining(ip: string, now = Date.now()): number {
  const entry = currentRecord(ip, now);
  if (!entry || entry.lockedUntil <= now) return 0;
  return Math.ceil((entry.lockedUntil - now) / 1000);
}

export function recordLoginFailure(ip: string, now = Date.now()): number {
  const entry = currentRecord(ip, now);
  if (!entry) {
    failures.set(ip, { count: 1, firstAt: now, lockedUntil: 0 });
    return 0;
  }
  entry.count += 1;
  if (entry.count >= MAX_LOGIN_FAILURES) {
    entry.lockedUntil = now + LOCKOUT_SECONDS * 1000;
    return LOCKOUT_SECONDS;
  }
  return 0;
}

export function clearLoginFailures(ip: string): void {
  failures.delete(ip);
}

export function resetLoginLockouts(): void {
  failures.clear();
}
