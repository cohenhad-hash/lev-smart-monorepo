import test from "node:test";
import assert from "node:assert/strict";
import { MAX_SUBMISSION_BYTES, SUBMISSION_FORMATS, validateSubmissionFile,
  validateSubmissionReceipt } from "../src/features/submissions/submissionValidation.js";

const file = (overrides = {}) => ({ name:"answer.pdf", size: 1234, type: "application/pdf", ...overrides });
test("accepts exact 10 MB and rejects one byte beyond", () => {
  assert.equal(validateSubmissionFile(file({size:MAX_SUBMISSION_BYTES})), "");
  assert.match(validateSubmissionFile(file({size:MAX_SUBMISSION_BYTES+1})), /10MB/);
});
test("rejects absent, empty and nonsensical file sizes", () => {
  for (const value of [null, file({size:0}), file({size:-1}), file({size:NaN}), file({size:1.5})])
    assert.notEqual(validateSubmissionFile(value), "");
});
test("supports each provisional format, including uppercase extension", () => {
  for (const [extension, type] of Object.entries(SUBMISSION_FORMATS))
    assert.equal(validateSubmissionFile(file({name:"answer"+extension.toUpperCase(), type})), "");
});
test("rejects executable, mismatched MIME and unsafe names", () => {
  for (const value of [
    file({name:"answer.exe"}), file({name:"answer.pdf",type:"image/png"}),
    file({name:"../answer.pdf"}), file({name:"bad\\answer.pdf"}), file({name:".pdf"}),
    file({name:"bad\n.pdf"}), file({name:"answer.pdf.exe"})])
    assert.notEqual(validateSubmissionFile(value), "");
});
test("missing browser MIME is allowed only for server-side byte verification", () => {
  assert.equal(validateSubmissionFile(file({type:""})), "");
  assert.notEqual(validateSubmissionFile(file({name:"answer.html",type:""})), "");
});
const receipt = { id:"submission-a", course_id:"course-a", assignment_id:"assignment-a",
  original_filename:"answer.pdf", size_bytes:1234, submitted_at:"2026-12-23T12:00:00Z" };
test("only valid matching server receipt confirms a submission", () => {
  assert.deepEqual(validateSubmissionReceipt(receipt,"course-a","assignment-a"),receipt);
  for (const value of [null, {...receipt, assignment_id:"wrong"}, {...receipt, course_id:"wrong"},
    {...receipt, submitted_at:"invalid"}, {...receipt, size_bytes:0}, {...receipt, id:""}])
    assert.throws(() => validateSubmissionReceipt(value,"course-a","assignment-a"));
});

import { createSubmissionApi } from "../src/features/submissions/submissionApi.js";
const params = {courseId:"course-a", assignmentId:"assignment-a", accessToken:"test-session"};
test("GET reads own persisted submission; null is only successful absence", async () => {
  const api = createSubmissionApi({baseUrl:"http://localhost:8000",fetchImpl:async (url,opts) => {
    assert.match(url, /courses\/course-a\/assignments\/assignment-a\/submissions\/mine$/);
    assert.equal(opts.method,"GET");
    assert.equal(opts.headers.Authorization,"Bearer test-session");
    assert.equal(opts.cache,"no-store");
    return new Response(JSON.stringify(receipt),{status:200});
  }});
  assert.deepEqual(await api.getSubmission(params),receipt);
  const missing = createSubmissionApi({baseUrl:"http://localhost:8000",fetchImpl:async () => new Response("null",{status:200})});
  assert.equal(await missing.getSubmission(params),null);
});
test("POST submits file only and requires 201 plus validated receipt", async () => {
  const pdf = new File(["%PDF-1.7"],"answer.pdf",{type:"application/pdf"});
  const api = createSubmissionApi({baseUrl:"http://localhost:8000/",fetchImpl:async (url,opts) => {
    assert.equal(url,"http://localhost:8000/api/courses/course-a/assignments/assignment-a/submissions");
    assert.equal(opts.method,"POST");
    assert.equal(opts.headers.Authorization,"Bearer test-session");
    assert.equal(opts.headers["Content-Type"],undefined);
    assert.deepEqual([...opts.body.keys()],["file"]);
    assert.equal(opts.body.get("file").name,"answer.pdf");
    return new Response(JSON.stringify(receipt),{status:201});
  }});
  assert.deepEqual(await api.submitSubmission({...params,file:pdf}),receipt);
  const wrong = createSubmissionApi({baseUrl:"http://localhost:8000",fetchImpl:async () => new Response(JSON.stringify(receipt),{status:200})});
  await assert.rejects(wrong.submitSubmission({...params,file:pdf}));
});
test("authorization and storage errors never masquerade as successful submission", async () => {
  for (const status of [401,403,404,409,413,500,503]) {
    const api = createSubmissionApi({baseUrl:"http://localhost:8000",fetchImpl: async () => new Response("{}", {status})});
    await assert.rejects(api.getSubmission(params));
  }
  let called = false;
  const api = createSubmissionApi({baseUrl:"http://localhost:8000",fetchImpl:async () => {called=true;}});
  await assert.rejects(api.getSubmission({...params,accessToken:""}));
  await assert.rejects(api.submitSubmission({...params,file:null}));
  assert.equal(called,false);
});
