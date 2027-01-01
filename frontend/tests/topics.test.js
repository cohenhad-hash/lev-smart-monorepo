import test from "node:test";
import assert from "node:assert/strict";
import { requestTopics } from "../src/features/courses/services/topicsService.js";

test("topic requests use the course, token and trimmed name", async (t) => {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, options) => {
    calls.push([new URL(url).pathname, options]);
    return Response.json(options.body ? JSON.parse(options.body) : []);
  });
  assert.deepEqual(await requestTopics("a", "owner", { name: " Week 1 " }), { name: "Week 1" });
  assert.deepEqual(await requestTopics("b", "student"), []);
  assert.deepEqual(calls.map(([path, o]) => [path, o.method, o.headers.Authorization]), [
    ["/api/courses/a/topics", "POST", "Bearer owner"],
    ["/api/courses/b/topics", "GET", "Bearer student"],
  ]);
});

for (const status of [401, 403, 404, 422, 502]) {
  test(`topics reject HTTP ${status}`, async (t) => {
    t.mock.method(globalThis, "fetch", async () => new Response(null, { status }));
    await assert.rejects(requestTopics("a", "token"));
  });
}
