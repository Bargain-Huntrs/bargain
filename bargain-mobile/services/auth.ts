// Session service — access + refresh JWTs live in the OS keychain
// (expo-secure-store) with an AsyncStorage fallback for environments where
// the native module isn't linked (same pattern as clipstakes-mobile).
// User profile + the onboarding flag are plain AsyncStorage — not credentials.
//
// bargain-api auth flow (FastAPI, /api/v1/auth):
//   POST /login | /register → {accessToken(1h), refreshToken(14d), user}
//   POST /refresh {token: refreshToken} → {accessToken, expiresIn}
//   GET  /me (Bearer accessToken) → profile
// The refresh token is also stored server-side on the user row — a 401 from
// /refresh means the session was rotated/revoked; the app signs out.

import AsyncStorage from '@react-native-async-storage/async-storage';
import { api, fetchMe, setTokenRefresher, type MeProfile } from './api';
import { cacheClear } from './cache';

const TOKEN_KEY = 'bargain.token';
const REFRESH_KEY = 'bargain.refresh';
const USER_KEY = 'bargain.user';
export const ONBOARD_KEY = 'bargain.onboarded.v1';

export type SessionUser = MeProfile;

// ---- storage --------------------------------------------------------------

// expo-secure-store is lazy-required, same convention as services/push.ts —
// a binary built before the module was linked (or an OTA shipped to one)
// must fall back to AsyncStorage, not crash at import time.
type SecureStoreModule = typeof import('expo-secure-store');
let secureStoreMod: SecureStoreModule | null | undefined;

function secureStore(): SecureStoreModule | null {
  if (secureStoreMod === undefined) {
    try {
      secureStoreMod = require('expo-secure-store') as SecureStoreModule;
    } catch {
      secureStoreMod = null;
    }
  }
  return secureStoreMod ?? null;
}

async function secureSet(key: string, value: string): Promise<void> {
  const S = secureStore();
  if (S) {
    try {
      await S.setItemAsync(key, value);
      return;
    } catch {
      /* store threw — fall through to AsyncStorage */
    }
  }
  await AsyncStorage.setItem(key, value);
}

async function secureGet(key: string): Promise<string | null> {
  const S = secureStore();
  if (S) {
    try {
      const v = await S.getItemAsync(key);
      if (v !== null) return v;
      // fall through — may have been written by the AsyncStorage fallback
    } catch {
      /* native module threw — use AsyncStorage */
    }
  }
  return AsyncStorage.getItem(key);
}

async function secureDel(key: string): Promise<void> {
  const S = secureStore();
  if (S) {
    try {
      await S.deleteItemAsync(key);
    } catch {
      /* ignore */
    }
  }
  await AsyncStorage.removeItem(key).catch(() => {});
}

// ---- jwt ------------------------------------------------------------------

/**
 * Decode a base64url JWT segment without relying on `atob`.
 *
 * Hermes has not historically guaranteed browser base64 globals; when `atob`
 * is absent the previous implementation threw inside `isJwtExpired`, marked
 * every access/refresh token expired, and made restored sessions unusable.
 * Keeping the tiny decoder here avoids a dependency for one JWT claim.
 */
function decodeBase64Url(segment: string): string {
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
  const normalized = segment.replace(/-/g, '+').replace(/_/g, '/').replace(/=+$/, '');
  let buffer = 0;
  let bits = 0;
  const bytes: number[] = [];
  for (const ch of normalized) {
    const value = alphabet.indexOf(ch);
    if (value < 0) throw new Error('invalid base64');
    buffer = (buffer << 6) | value;
    bits += 6;
    if (bits >= 8) {
      bits -= 8;
      bytes.push((buffer >> bits) & 0xff);
    }
  }
  return decodeURIComponent(
    bytes.map((b) => '%' + b.toString(16).padStart(2, '0')).join(''),
  );
}

/** Decode the exp claim — tokens are self-issued {sub,exp,type?} JWTs. */
export function isJwtExpired(token: string, skewMs = 30000): boolean {
  try {
    const payload = JSON.parse(decodeBase64Url(token.split('.')[1] || ''));
    return !payload.exp || payload.exp * 1000 < Date.now() + skewMs;
  } catch {
    return true;
  }
}

// ---- session --------------------------------------------------------------

interface AuthResponse {
  accessToken: string;
  refreshToken: string;
  user: MeProfile & { phoneNumber?: string | null };
}

async function storeSession(res: AuthResponse): Promise<SessionUser> {
  await secureSet(TOKEN_KEY, res.accessToken);
  if (res.refreshToken) await secureSet(REFRESH_KEY, res.refreshToken);
  const user = res.user as SessionUser;
  await AsyncStorage.setItem(USER_KEY, JSON.stringify(user)).catch(() => {});
  return user;
}

export async function signIn(email: string, password: string): Promise<SessionUser> {
  const res = await api<AuthResponse>('/api/v1/auth/login', { body: { email, password } });
  return storeSession(res);
}

/**
 * Register — phone numbers are optional and are only stored after SMS
 * verification. Mobile signup therefore collects no phone number; users can
 * verify one later from the web dashboard for SMS alerts.
 */
export async function signUp(
  email: string,
  password: string,
  firstName?: string,
  lastName?: string,
): Promise<SessionUser> {
  const first = firstName?.trim();
  const last = lastName?.trim();
  const res = await api<AuthResponse>('/api/v1/auth/register', {
    body: {
      email,
      password,
      ...(first ? { firstName: first } : {}),
      ...(last ? { lastName: last } : {}),
    },
  });
  return storeSession(res);
}

/** Swap the 14-day refresh token for a fresh 1-hour access token. */
async function refreshAccess(): Promise<string | null> {
  const refreshToken = await secureGet(REFRESH_KEY);
  if (!refreshToken || isJwtExpired(refreshToken)) return null;
  try {
    const res = await api<{ accessToken: string }>('/api/v1/auth/refresh', {
      body: { token: refreshToken },
    });
    await secureSet(TOKEN_KEY, res.accessToken);
    return res.accessToken;
  } catch (e: any) {
    if (e?.status === 401) return null; // revoked/rotated — hard sign-out
    throw e; // network — caller decides
  }
}

// Wire the API layer's 401 retry: an authed call that gets rejected triggers
// one refresh + retry before the error reaches the screen (see services/api.ts).
setTokenRefresher(refreshAccess);

/**
 * A usable access token: returns the stored one when fresh, otherwise tries
 * /refresh. Null means signed out for real.
 */
export async function getFreshToken(): Promise<string | null> {
  const token = await secureGet(TOKEN_KEY);
  if (token && !isJwtExpired(token)) return token;
  try {
    return await refreshAccess();
  } catch {
    return token; // network down — return the stale token, calls will retry
  }
}

export interface StoredSession {
  token: string;
  user: SessionUser | null;
  /** true when the token is present but /me couldn't confirm it. */
  unverified?: boolean;
}

/**
 * Restore at boot: read the keychain tokens + cached profile, refresh the
 * access token if stale, then confirm with GET /me. A 401 clears the session;
 * a network failure keeps it (unverified) so the app still opens offline.
 */
export async function restore(): Promise<StoredSession | null> {
  const token = await getFreshToken();
  if (!token) {
    await signOut();
    return null;
  }
  const cached = await AsyncStorage.getItem(USER_KEY)
    .then((raw) => (raw ? (JSON.parse(raw) as SessionUser) : null))
    .catch(() => null);
  try {
    const user = await fetchMe(token);
    await AsyncStorage.setItem(USER_KEY, JSON.stringify(user)).catch(() => {});
    return { token, user };
  } catch (e: any) {
    if (e?.status === 401) {
      await signOut();
      return null;
    }
    return { token, user: cached, unverified: true };
  }
}

export async function refreshUser(token: string): Promise<SessionUser | null> {
  const user = await fetchMe(token);
  await AsyncStorage.setItem(USER_KEY, JSON.stringify(user)).catch(() => {});
  return user;
}

export async function signOut(): Promise<void> {
  const refreshToken = await secureGet(REFRESH_KEY);
  if (refreshToken) {
    try {
      await api('/api/v1/auth/logout', { body: { token: refreshToken } });
    } catch {
      // Local sign-out must still succeed when the network/API is unavailable.
    }
  }
  await secureDel(TOKEN_KEY);
  await secureDel(REFRESH_KEY);
  await AsyncStorage.removeItem(USER_KEY).catch(() => {});
  // User-scoped snapshots must not linger for the next account on this device.
  await Promise.all([
    cacheClear('watchlist'),
    cacheClear('alerts'),
  ]).catch(() => {});
}

export const getToken = () => getFreshToken();
