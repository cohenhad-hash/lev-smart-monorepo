import test from "node:test";
import assert from "node:assert/strict";
import { getAccessToken, loginUser, verifyOtpCode } from "../src/features/auth/services/authService.js";

function installSessionStorage(t) {
  const previousStorage = globalThis.sessionStorage;
  const values = new Map();
  Object.defineProperty(globalThis, "sessionStorage", {
    configurable: true,
    value: {
      getItem(key) {
        return values.has(key) ? values.get(key) : null;
      },
      setItem(key, value) {
        values.set(key, String(value));
      },
      removeItem(key) {
        values.delete(key);
      },
    },
  });

  t.after(() => {
    if (previousStorage === undefined) {
      delete globalThis.sessionStorage;
    } else {
      Object.defineProperty(globalThis, "sessionStorage", {
        configurable: true,
        value: previousStorage,
      });
    }
  });
}

test("login requiring 2FA does not store a full access token", async (t) => {
  installSessionStorage(t);
  t.mock.method(globalThis, "fetch", async () =>
    Response.json({
      requiresTwoFactor: true,
      accessToken: null,
      user: { id: "user-1" },
    })
  );

  await loginUser({ email: "student@example.com", password: "password" });

  assert.equal(getAccessToken(), null);
});

test("successful OTP verification stores the access token", async (t) => {
  installSessionStorage(t);
  t.mock.method(globalThis, "fetch", async () =>
    Response.json({ accessToken: "signed-access-token" })
  );

  await verifyOtpCode({ email: "student@example.com", code: "123456" });

  assert.equal(getAccessToken(), "signed-access-token");
});

for (const [detail, expectedMessage] of [
  ["Invalid 2FA code", "הקוד שגוי. בדקו אותו ונסו שוב."],
  ["2FA code expired", "הקוד פג תוקף. התחברו מחדש כדי לקבל קוד חדש."],
  ["No pending 2FA code found", "לא נמצאה בקשת אימות פעילה. התחברו מחדש."],
]) {
  test(`OTP 401 "${detail}" maps to a clear Hebrew message`, async (t) => {
    installSessionStorage(t);
    t.mock.method(globalThis, "fetch", async () =>
      Response.json({ detail }, { status: 401 })
    );

    await assert.rejects(
      verifyOtpCode({ email: "student@example.com", code: "123456" }),
      { message: expectedMessage }
    );
    assert.equal(getAccessToken(), null);
  });
}
