import test from "node:test";
import assert from "node:assert/strict";
import { getFile, groupMaterials, listMaterials } from "../src/features/courses/services/materialsService.js";

test("empty folders and unmapped materials remain visible", () => {
  const groups = groupMaterials([{id:1}, {id:2}], [{topic_id:1}, {topic_id:3}, {}]);
  assert.deepEqual(groups.map(g => g.files.length), [1,0,2]);
  assert.deepEqual(groupMaterials([], []), []);
});

test("root and folder records stay distinct", () => {
  const groups = groupMaterials([{id:1}, {id:2}], [{folder_id:1}, {folder_id:null}]);
  assert.deepEqual(groups.map(g => [g.id, g.files.length]), [["root",1],[1,1],[2,0]]);
});

test("anonymous access fails before fetch", async () => {
  await assert.rejects(listMaterials("a", ""), /להתחבר/);
});

test("network loss", async t => {
  t.mock.method(globalThis, "fetch", async () => {throw Error();});
  await assert.rejects(listMaterials("a", "user"), /שרת/);
});

for (const code of [401,403,404,415,503]) test("reject " + code, async t => {
  t.mock.method(globalThis, "fetch", async () => new Response(null, {status:code}));
  await assert.rejects(getFile("a","user",{id:"f"},false));
});

test("file request and download use student credentials", async t => {
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    assert.equal(opts.headers.Authorization, "Bearer user");
    assert.equal(new URL(url).pathname, "/api/courses/a/materials/f/file");
    const download = new URL(url).searchParams.get("download") === "true";
    return new Response("sample", {headers: {"Content-Type": download ? "application/octet-stream" : "application/pdf",
      "Content-Disposition": "attachment; filename*=UTF-8''a%20b.pdf"}});
  });
  for (const download of [true,false]) {
    const file = await getFile("a","user",{id:"f"},download);
    assert.equal(file.name, "a b.pdf");
    assert.equal(await file.blob.text(), "sample");
  }
});

test("do not render HTML", async t => {
  t.mock.method(globalThis, "fetch", async () => new Response("<p>", {headers:{"Content-Type":"text/html"}}));
  await assert.rejects(getFile("a","user",{id:"f"},false));
});
