import { useEffect, useRef, useState } from "react";
import { requestTopics } from "../services/topicsService.js";
import { getFile, groupMaterials, listFolders, listMaterials } from "../services/materialsService.js";
import "./CourseTopics.css";

export default function StudentMaterials({ courseId, accessToken }) {
  const [revision, refresh] = useState(0);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const active = useRef(null);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    active.current = controller;
    setResult(null);
    setPreview(null);
    setBusy(false);
    setError("");
    let timer;
    const reload = () => Promise.all([requestTopics(courseId, accessToken, { signal }).catch(() => null),
      listFolders(courseId, accessToken, signal).catch(() => null),
      listMaterials(courseId, accessToken, signal).catch(e => ({ error: e.message }))])
      .then(([legacy, folders, rows]) => {
        if (signal.aborted) return;
        const topics = [...(folders || []), ...(legacy || []).filter(topic =>
          !folders?.some(folder => folder.id === topic.id))];
        if (rows.error) {
          setPreview(null);
          setError("");
        }
        setResult({ topics, rows: rows.error ? [] : rows, failed: rows.error, folders });

        timer = setTimeout(reload, 3000);
      })
      .catch(e => {
        if (signal.aborted) return;
        setResult(null);
        setPreview(null);
        setError(e.message);
        controller.abort();
        setBusy(false);
      });
    reload();
    return () => { clearTimeout(timer); controller.abort(); };
  }, [courseId, accessToken, revision]);

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview.url); }, [preview]);

  async function openFile(row, download) {
    const { signal } = active.current;
    if (signal.aborted) return;
    setError("");
    setPreview(null);
    setBusy(true);
    try {
      const { blob, name } = await getFile(courseId, accessToken, row, download, signal);
      if (signal.aborted) return;
      const url = URL.createObjectURL(blob);
      if (download) {
        const link = document.createElement("a");
        link.href = url;
        link.download = name;
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 60000);
      } else setPreview({ url, name, size: blob.size });
    } catch (e) {
      if (!signal.aborted) setError(e.message);
    } finally {
      if (!signal.aborted) setBusy(false);
    }
  }

  return <section data-course-id={courseId} className="course-topics" dir="rtl" aria-label="חומרי לימוד">
    <h2>חומרי לימוד</h2>
    <button onClick={() => refresh(n => n + 1)}>רענון</button>
    {error && <p role="alert">{error}</p>}
    {((!result && !error) || busy) && <p role="status">טוען…</p>}
    {result?.folders === null && !result.failed && <p role="alert">טעינת התיקיות נכשלה. אפשר לנסות לרענן.</p>}
    {result?.failed && <p role="alert">{result.failed}</p>}
    {!result?.failed && result?.rows.length === 0 && <p>עדיין אין חומרי לימוד בקורס.</p>}
    {result && groupMaterials(result.topics || [], result.rows).map(group =>
      <details key={group.id} open>
        <summary>{group.name} ({group.files.length})</summary>
        {!result.failed && !group.files.length && <p>התיקייה ריקה</p>}
        <ul>{group.files.map(row => <li key={row.id}>
          <strong><bdi>{row.title}</bdi></strong>
          <div><bdi>{row.original_filename !== row.title && row.original_filename}</bdi> {row.mime_type} {row.created_at && new Date(row.created_at).toLocaleDateString("he-IL")}
            {row.size_bytes != null && " · " + row.size_bytes.toLocaleString("he-IL") + " בתים"}</div>
          <button disabled={busy} onClick={() => openFile(row, false)}>צפייה</button>{" "}
          <button disabled={busy} onClick={() => openFile(row, true)}>הורדה</button>
        </li>)}</ul>
      </details>)}
    {preview && <div>
      <p><bdi>{preview.name}</bdi> · {preview.size.toLocaleString("he-IL")} בתים</p>
      <button onClick={() => setPreview(null)}>סגירת תצוגה</button>
      <iframe title={preview.name} src={preview.url} width="100%" height="480" />
    </div>}
  </section>;
}
