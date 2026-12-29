import test from "node:test";
import assert from "node:assert/strict";
import {
  getCurrentUserRole,
  hasAnyPermission,
  hasPermission,
  PERMISSIONS,
  ROLES,
} from "../src/features/auth/permissions.js";

test("permission checks fail closed for absent, unknown and malformed input", () => {
  assert.equal(hasPermission(null, PERMISSIONS.USE_AI), false);
  assert.equal(hasPermission("unknown", PERMISSIONS.USE_AI), false);
  assert.equal(hasPermission("__proto__", PERMISSIONS.USE_AI), false);
  assert.equal(hasPermission(ROLES.ADMIN, "unknown:permission"), false);
  assert.equal(hasAnyPermission(null, [PERMISSIONS.USE_AI]), false);
  assert.equal(hasAnyPermission(ROLES.STUDENT, null), false);
});

test("permissions are granted by role and any matching permission", () => {
  assert.equal(hasPermission(ROLES.STUDENT, PERMISSIONS.USE_AI), true);
  assert.equal(hasPermission(ROLES.STUDENT, PERMISSIONS.CREATE_COURSES), false);
  assert.equal(
    hasAnyPermission(ROLES.STUDENT, [
      PERMISSIONS.CREATE_COURSES,
      PERMISSIONS.VIEW_COURSES,
    ]),
    true,
  );
  assert.equal(
    hasAnyPermission(ROLES.STUDENT, [PERMISSIONS.CREATE_COURSES]),
    false,
  );
});

test("current role is read safely from the existing session user", (t) => {
  const previousWindow = globalThis.window;
  t.after(() => {
    if (previousWindow === undefined) {
      delete globalThis.window;
    } else {
      globalThis.window = previousWindow;
    }
  });

  globalThis.window = {
    sessionStorage: {
      getItem: () => JSON.stringify({ role: ROLES.LECTURER }),
    },
  };
  assert.equal(getCurrentUserRole(), ROLES.LECTURER);

  globalThis.window.sessionStorage.getItem = () =>
    JSON.stringify({ role: "unknown" });
  assert.equal(getCurrentUserRole(), null);

  globalThis.window.sessionStorage.getItem = () => "invalid json";
  assert.equal(getCurrentUserRole(), null);

  globalThis.window.sessionStorage.getItem = () => {
    throw new Error("storage unavailable");
  };
  assert.equal(getCurrentUserRole(), null);
});
