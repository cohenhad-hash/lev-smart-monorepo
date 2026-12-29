import test from "node:test";
import assert from "node:assert/strict";
import { parseForbiddenError } from "../src/features/auth/utils/forbiddenError.js";

test("parses a structured RBAC 403 without exposing its technical message", () => {
  const result = parseForbiddenError({
    status: 403,
    data: {
      detail: {
        code: "FORBIDDEN",
        message: "Internal authorization detail",
        required_permission: "courses:create",
      },
    },
  });

  assert.equal(result.isForbidden, true);
  assert.match(result.message, /אין לך הרשאה/);
  assert.doesNotMatch(result.message, /Internal authorization detail/);
  assert.equal(result.requiredPermission, "courses:create");
});

test("does not classify a two-factor response as an RBAC denial", () => {
  const result = parseForbiddenError({
    status: 403,
    data: { detail: { code: "2FA_REQUIRED" } },
  });

  assert.deepEqual(result, {
    isForbidden: false,
    message: "",
    requiredPermission: null,
  });
});

test("does not classify a 401 as an RBAC denial", () => {
  assert.equal(
    parseForbiddenError({ status: 401, data: {} }).isForbidden,
    false,
  );
});

test("uses a safe fallback for a 403 without structured detail", () => {
  const result = parseForbiddenError({ status: 403, data: {} });

  assert.equal(result.isForbidden, true);
  assert.match(result.message, /אין לך הרשאה/);
  assert.equal(result.requiredPermission, null);
});

test("does not classify a response marked as requiring 2FA", () => {
  assert.equal(
    parseForbiddenError({
      status: 403,
      data: { requires_2fa: true, detail: { code: "FORBIDDEN" } },
    }).isForbidden,
    false,
  );
  assert.equal(
    parseForbiddenError({
      status: 403,
      data: { code: "2FA_REQUIRED" },
    }).isForbidden,
    false,
  );
});
