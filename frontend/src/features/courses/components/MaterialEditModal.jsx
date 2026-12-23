import React, { useState, useEffect } from "react";
import { updateMaterial, deleteMaterial } from "../services/materialsService.js";

export default function MaterialEditModal({
  isOpen,
  onClose,
  courseId,
  material,
  accessToken,
  onSaved,
  onDeleted,
}) {
  const [title, setTitle] = useState(material?.title || "");
  const [description, setDescription] = useState(material?.description || "");
  const [topicId, setTopicId] = useState(material?.topic_id || "");
  const [file, setFile] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (isOpen) {
      setTitle(material?.title || "");
      setDescription(material?.description || "");
      setTopicId(material?.topic_id || "");
      setFile(null);
      setError("");
      setSaving(false);
    }
  }, [isOpen, material]);

  if (!isOpen) return null;

  async function handleSave(e) {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      const updated = await updateMaterial(courseId, material.id, accessToken, {
        title,
        description,
        topic_id: topicId || null,
        file,
      });
      onSaved?.(updated);
      onClose?.();
    } catch (err) {
      setError(err?.message || "שמירת החומר נכשלה.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!window.confirm("למחוק את החומר לצמיתות? לא ניתן לשחזר.")) return;
    setSaving(true);
    setError("");
    try {
      await deleteMaterial(courseId, material.id, accessToken);
      onDeleted?.(material.id);
      onClose?.();
    } catch (err) {
      setError(err?.message || "מחיקת החומר נכשלה.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div style={backdropStyle}>
      <div style={modalStyle}>
        <h3>עריכת חומר</h3>
        {error && <div style={errorStyle}>{error}</div>}
        <form onSubmit={handleSave}>
          <label style={labelStyle}>
            כותרת
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              style={inputStyle}
              maxLength={255}
              required
            />
          </label>

          <label style={labelStyle}>
            תיאור
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              style={{ ...inputStyle, height: 80 }}
            />
          </label>

          <label style={labelStyle}>
            מזהה נושא (אופציונלי)
            <input
              type="text"
              value={topicId || ""}
              onChange={(e) => setTopicId(e.target.value)}
              style={inputStyle}
              placeholder="UUID"
            />
          </label>

          <label style={labelStyle}>
            החלפת קובץ (אופציונלי)
            <input type="file" onChange={(e) => setFile(e.target.files?.[0] || null)} />
          </label>

          <div style={actionsStyle}>
            <button type="button" onClick={onClose} disabled={saving}>
              ביטול
            </button>
            <button type="button" onClick={handleDelete} disabled={saving} style={{ marginInlineStart: 8, color: "#c00" }}>
              מחיקה
            </button>
            <button type="submit" disabled={saving} style={{ marginInlineStart: "auto" }}>
              {saving ? "שומר..." : "שמירה"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

const backdropStyle = {
  position: "fixed",
  inset: 0,
  background: "rgba(0,0,0,0.4)",
  display: "flex",
  alignItems: "center",
  justifyContent: "center",
  zIndex: 1000,
};

const modalStyle = {
  background: "#fff",
  borderRadius: 8,
  padding: 16,
  minWidth: 360,
  maxWidth: 520,
  boxShadow: "0 10px 30px rgba(0,0,0,0.2)",
};

const labelStyle = { display: "block", margin: "8px 0" };
const inputStyle = { display: "block", width: "100%", padding: 8 };
const actionsStyle = { display: "flex", alignItems: "center", marginTop: 12 };
const errorStyle = { background: "#fee", color: "#900", padding: 8, borderRadius: 6, marginBottom: 8 };
