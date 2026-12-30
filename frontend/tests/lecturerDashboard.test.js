import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { getLecturerDashboardData } from "../src/features/dashboards/services/lecturerDashboardService.js";

function tokenFor(userId) {
  return `x.${Buffer.from(JSON.stringify({ sub: userId })).toString("base64")}.x`;
}

const storage = new Map();
globalThis.sessionStorage = {
  getItem(key) {
    return storage.get(key) ?? null;
  },
  setItem(key, value) {
    storage.set(key, value);
  },
  removeItem(key) {
    storage.delete(key);
  },
};

test("lecturer dashboard clears auth token and rejects 401/403", async (t) => {
  const statuses = [401, 403];
  let statusIndex = 0;
  storage.set("lev_smart_access_token", tokenFor("lecturer-1"));
  t.mock.method(globalThis, "fetch", async () => (
    new Response(null, { status: statuses[statusIndex++] })
  ));

  await assert.rejects(getLecturerDashboardData(), (error) => error.status === 401);
  assert.equal(sessionStorage.getItem("lev_smart_access_token"), null);

  storage.set("lev_smart_access_token", tokenFor("lecturer-1"));
  await assert.rejects(getLecturerDashboardData(), (error) => error.status === 403);
  assert.equal(sessionStorage.getItem("lev_smart_access_token"), null);
});

test("lecturer dashboard exposes 503 and does not fall back to mock", async (t) => {
  sessionStorage.setItem("lev_smart_access_token", tokenFor("lecturer-1"));
  t.mock.method(globalThis, "fetch", async () => new Response(null, { status: 503 }));
  await assert.rejects(getLecturerDashboardData(), (error) => error.status === 503);
});

test("lecturer dashboard page uses create path, empty state, and error retries", async () => {
  const source = await readFile(
    new URL("../src/features/dashboards/pages/LecturerDashboardPage.jsx", import.meta.url),
    "utf8",
  );
  assert.match(source, /to="\/courses\/create"/);
  assert.match(source, /אין קורסים להצגה כרגע/);
  assert.match(source, /serverUnavailable/);
  assert.match(source, /נסה שוב/);
});
