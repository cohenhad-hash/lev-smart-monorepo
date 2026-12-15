const base = import.meta.env?.VITE_API_URL || "http://localhost:8000";

async function request(path, token, options) {
  const response = await fetch(`${base}/api/courses/${path}`, {
    ...options,
    headers: {
      Authorization: `Bearer ${token}`,
      ...(options.body && { "Content-Type": "application/json" }),
    },
  });
  if (!response.ok) {
    const messages = {
      401: "יש להתחבר מחדש.",
      403: "אין הרשאה לרשום סטודנטים לקורס הזה.",
      404: "לא נמצא חשבון סטודנט מתאים.",
      409: "הסטודנט כבר משויך לקורס.",
      422: "בדקו את כתובת הדוא״ל והקורס.",
    };
    throw new Error(messages[response.status] || "הפעולה נכשלה. נסו שוב.");
  }
  return response;
}

export async function teachingCourses(token, signal) {
  const response = await request("teaching", token, { signal });
  return response.json();
}

export async function enrollStudent(token, courseId, email) {
  await request(`${encodeURIComponent(courseId)}/enrollments`, token, {
    method: "POST",
    body: JSON.stringify({ email: email.trim() }),
  });
}
