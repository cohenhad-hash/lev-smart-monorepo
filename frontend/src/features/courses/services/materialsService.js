const API = import.meta.env?.VITE_API_URL || "http://localhost:8000";

async function request(course, token, suffix, signal) {
  if (!token) throw new Error("יש להתחבר מחדש");
  let response;
  try {
    response = await fetch(API + "/api/courses/" + encodeURIComponent(course) + "/materials" + suffix,
      { headers: { Authorization: "Bearer " + token }, signal, cache: "no-store" });
  } catch {
    throw new Error("אין חיבור לשרת. נסו שוב");
  }
  const errors = {401: "יש להתחבר מחדש", 403: "אין הרשאה לקורס", 404: "הקובץ לא נמצא",
    415: "התצוגה אינה נתמכת. אפשר להוריד את הקובץ", 503: "השירות אינו זמין כרגע"};
  if (!response.ok) throw new Error(errors[response.status] || "טעינת החומרים נכשלה");
  return response;
}

export async function listMaterials(course, token, signal) {
  const rows = await (await request(course, token, "", signal)).json();
  if (!Array.isArray(rows)) throw new Error("רשימת החומרים אינה תקינה");
  return rows;
}

export async function listFolders(course, token, signal) {
  return (await request(course, token, "/folders", signal)).json();
}

export function groupMaterials(topics, rows) {
  const groups = topics.map(t => ({ ...t, files: [] }));
  const index = new Map(groups.map(g => [g.id, g]));
  const other = { id: "other", name: "חומרים ללא תיקייה מזוהה", files: [] };
  const root = { id: "root", name: "חומרי הקורס", files: [] };
  for (const row of rows) {
    const folder = row.folder_id === null ? root : index.get(row.folder_id ?? row.topic_id);
    (folder || other).files.push(row);
  }
  if (root.files.length) groups.unshift(root);
  if (other.files.length) groups.push(other);
  return groups;
}

export async function getFile(course, token, row, download, signal) {
  const response = await request(course, token, "/" + encodeURIComponent(row.id) +
    "/file?download=" + download, signal);
  const blob = await response.blob();
  if (!download && !/^(application\/pdf|image\/(jpeg|png)|text\/plain)(;|$)/i.test(blob.type))
    throw new Error("לא ניתן להציג קובץ זה");
  const encoded = response.headers.get("Content-Disposition")?.match(/filename\*=UTF-8''([^;]+)/i);
  return { blob, name: encoded ? decodeURIComponent(encoded[1]) : row.original_filename || row.title };
}
