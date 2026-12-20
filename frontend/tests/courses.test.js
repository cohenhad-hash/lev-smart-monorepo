import test from "node:test";
import assert from "node:assert/strict";
import { createCourse } from "../src/features/courses/services/coursesService.js";
import { fetchMyCourses } from "../src/features/courses/services/myCoursesService.js";
import { teachingCourses, enrollStudent } from "../src/features/courses/services/enrollmentService.js";

test("authenticated enrollment and student requests", async (t) => {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, options) => {
    calls.push([url, options]);
    return options.method === "POST" ? new Response(null, { status: 204 }) : Response.json([]);
  });
  await teachingCourses("teacher");
  await enrollStudent("teacher", "course", " a@example.org ");
  assert.deepEqual(await fetchMyCourses("student"), []);
  assert.deepEqual(calls.map(([url]) => new URL(url).pathname), [
    "/api/courses/teaching", "/api/courses/course/enrollments", "/api/courses/mine",
  ]);
  assert.deepEqual(JSON.parse(calls[1][1].body), { email: "a@example.org" });
  assert.equal(calls[1][1].headers.Authorization, "Bearer teacher");
  assert.equal(calls[2][1].headers.Authorization, "Bearer student");
});

for (const status of [401, 403, 404, 409, 422, 502]) {
  test(`enrollment rejects HTTP ${status}`, async (t) => {
    t.mock.method(globalThis, "fetch", async () => new Response(null, { status }));
    await assert.rejects(enrollStudent("teacher", "course", "a@example.org"));
  });
}

test("creation requires confirmation and translates validation errors", async (t) => {
  const replies = [Response.json({ id: "1" }, { status: 201 }), Response.json({}),
    Response.json({ detail: [{}] }, { status: 422 }), new Response(null, { status: 409 })];
  t.mock.method(globalThis, "fetch", async () => replies.shift());
  assert.equal((await createCourse({})).id, "1");
  await assert.rejects(createCourse({}), /אישור/);
  await assert.rejects(createCourse({}), /בדקו/);
  await assert.rejects(createCourse({}), /כבר קיים/);
});
