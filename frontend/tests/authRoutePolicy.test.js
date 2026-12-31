import test from "node:test";
import assert from "node:assert/strict";

import { getProtectedRouteRedirect } from "../src/features/auth/services/authRoutePolicy.js";

test("protected routes redirect to login when no access token is stored", () => {
  assert.equal(getProtectedRouteRedirect(null), "/login");
  assert.equal(getProtectedRouteRedirect(""), "/login");
  assert.equal(getProtectedRouteRedirect("   "), "/login");
});

test("protected routes allow a non-empty access token", () => {
  assert.equal(getProtectedRouteRedirect("signed-token"), null);
});
