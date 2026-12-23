import { validateSubmissionFile, validateSubmissionReceipt } from "./submissionValidation.js";

// Proposed US72 route. The actual endpoint can be selected by the integrator
// once US68 defines the assignment contract. Not connected to a live app route.
export function createSubmissionApi({ baseUrl, fetchImpl = globalThis.fetch,
  endpoint = (courseId, assignmentId) =>
    `/api/courses/${encodeURIComponent(courseId)}/assignments/${encodeURIComponent(assignmentId)}/submissions/mine` }) {
  const origin = baseUrl.replace(/\/$/, "");

  async function request({ courseId, assignmentId, accessToken, signal, file }) {
    if (!accessToken) throw new Error("יש להתחבר מחדש.");
    if (!courseId || !assignmentId) throw new Error("פרטי המטלה אינם תקינים.");
    const headers = { Authorization: `Bearer ${accessToken}` };
    let body;
    if (file !== undefined) {
      const invalid = validateSubmissionFile(file);
      if (invalid) throw new Error(invalid);
      body = new FormData();
      body.append("file", file);
    }
    let response;
    try {
      response = await fetchImpl(origin + endpoint(courseId, assignmentId), {
        method: file === undefined ? "GET" : "POST", headers, body, signal,
        cache: "no-store", redirect: "error",
      });
    } catch (error) {
      if (signal?.aborted) throw error;
      throw new Error("לא התקבלה תשובה מהשרת. יש לבדוק את מצב ההגשה לפני ניסיון נוסף.");
    }
    const messages = {
      400: "הקובץ או פרטי המטלה אינם תקינים.",
      401: "יש להתחבר מחדש.",
      403: "אין הרשאה להגשת מטלה זו.",
      404: "המטלה אינה זמינה.",
      409: "כבר קיימת הגשה למטלה. יש לבדוק את מצב ההגשה.",
      413: "הקובץ גדול מדי. הגודל המרבי הוא 10MB.",
      415: "סוג הקובץ אינו נתמך.",
    };
    const expected = file === undefined ? 200 : 201;
    if (response.status !== expected) throw new Error(messages[response.status] ||
      "לא התקבל אישור תקין מהשרת. יש לבדוק את מצב ההגשה.");
    let record;
    try { record = await response.json(); }
    catch { throw new Error("התקבלה תשובה לא תקינה מהשרת."); }
    if (file === undefined && record === null) return null;
    return validateSubmissionReceipt(record, courseId, assignmentId);
  }

  return {
    getSubmission: ({ courseId, assignmentId, accessToken, signal }) =>
      request({ courseId, assignmentId, accessToken, signal }),
    submitSubmission: ({ courseId, assignmentId, accessToken, signal, file }) =>
      request({ courseId, assignmentId, accessToken, signal, file: file ?? null }),
  };
}
