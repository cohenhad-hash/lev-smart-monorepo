import test from "node:test";
import assert from "node:assert/strict";

import {
  AUTH_TOKEN_KEY,
  AUTH_USER_KEY,
  PENDING_2FA_EMAIL_KEY,
  getAccessToken,
  logoutUser,
} from "../src/features/auth/services/authService.js";
import { getProtectedRouteRedirect } from "../src/features/auth/services/authRoutePolicy.js";

function installSessionStorage(t, initial = {}) {
  const values = new Map(Object.entries(initial));
  const previousDescriptor = Object.getOwnPropertyDescriptor(globalThis, "sessionStorage");
  const storage = {
    getItem(key) {
      return values.has(key) ? values.get(key) : null;
    },
    setItem(key, value) {
      values.set(key, String(value));
    },
    removeItem(key) {
      values.delete(key);
    },
  };

  Object.defineProperty(globalThis, "sessionStorage", {
    configurable: true,
    value: storage,
  });
  t.after(() => {
    if (previousDescriptor) {
      Object.defineProperty(globalThis, "sessionStorage", previousDescriptor);
    } else {
      delete globalThis.sessionStorage;
    }
  });

  return storage;
}

test("logout sends the bearer token and clears all auth session keys on HTTP error", async (t) => {
  const storage = installSessionStorage(t, {
    [AUTH_TOKEN_KEY]: "current-token",
    [AUTH_USER_KEY]: JSON.stringify({ id: "user-1" }),
    [PENDING_2FA_EMAIL_KEY]: "user@example.com",
    accessToken: "legacy-token",
  });
  let call;
  t.mock.method(globalThis, "fetch", async (url, options) => {
    call = { url, options };
    return new Response(null, { status: 401 });
  });

  await logoutUser();

  assert.equal(getAccessToken(), null);
  assert.equal(storage.getItem(AUTH_USER_KEY), null);
  assert.equal(storage.getItem(PENDING_2FA_EMAIL_KEY), null);
  assert.equal(storage.getItem("accessToken"), null);
  assert.equal(new URL(call.url).pathname, "/auth/logout");
  assert.equal(call.options.method, "POST");
  assert.equal(call.options.headers.Authorization, "Bearer current-token");
});

test("logout clears local auth state when the server is unreachable", async (t) => {
  const storage = installSessionStorage(t, {
    [AUTH_TOKEN_KEY]: "current-token",
    [AUTH_USER_KEY]: "user-state",
    [PENDING_2FA_EMAIL_KEY]: "user@example.com",
  });
  t.mock.method(globalThis, "fetch", async () => {
    throw new Error("network unavailable");
  });

  await assert.doesNotReject(logoutUser());

  assert.equal(storage.getItem(AUTH_TOKEN_KEY), null);
  assert.equal(storage.getItem(AUTH_USER_KEY), null);
  assert.equal(storage.getItem(PENDING_2FA_EMAIL_KEY), null);
});

test("logout without a token still clears auth state without calling the server", async (t) => {
  const storage = installSessionStorage(t, {
    [AUTH_USER_KEY]: "user-state",
  });
  let fetchCalled = false;
  t.mock.method(globalThis, "fetch", async () => {
    fetchCalled = true;
    return Response.json({});
  });

  await logoutUser();

  assert.equal(fetchCalled, false);
  assert.equal(storage.getItem(AUTH_USER_KEY), null);
});

test("a fresh guard check after logout keeps protected routes closed", async (t) => {
  installSessionStorage(t, {
    [AUTH_TOKEN_KEY]: "current-token",
    [AUTH_USER_KEY]: "user-state",
  });
  t.mock.method(globalThis, "fetch", async () => Response.json({ success: true }));

  await logoutUser();

  const refreshedAccessToken = getAccessToken();
  assert.equal(refreshedAccessToken, null);
  assert.equal(getProtectedRouteRedirect(refreshedAccessToken), "/login");
});
