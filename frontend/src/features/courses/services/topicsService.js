const API = import.meta.env?.VITE_API_URL || "http://localhost:8000";

export async function requestTopics(courseId, token, { name, signal } = {}) {
  const writing = name !== undefined;
  let response;
  try {
    response = await fetch(`${API}/api/courses/${encodeURIComponent(courseId)}/topics`, {
      method: writing ? "POST" : "GET",
      signal,
      headers: {
        Authorization: `Bearer ${token}`,
        ...(writing && { "Content-Type": "application/json" }),
      },
      body: writing ? JSON.stringify({ name: name.trim() }) : undefined,
    });
  } catch {
    throw new Error("אין חיבור לשרת. נסו שוב.");
  }
  if (response.status === 401) throw new Error("יש להתחבר מחדש.");
  if ([403, 404].includes(response.status)) throw new Error("אין גישה לנושאים בקורס.");
  if (response.status === 422) throw new Error("יש להזין שם תקין עד 120 תווים.");
  if (!response.ok) throw new Error(writing ? "שמירת הנושא נכשלה." : "טעינת הנושאים נכשלה.");
  return response.json();
}
