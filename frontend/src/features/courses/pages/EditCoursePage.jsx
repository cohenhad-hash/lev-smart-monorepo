import CourseMaterialUpload from "../components/CourseMaterialUpload.jsx";
import CourseTopics from "../components/CourseTopics.jsx";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import CourseForm from "../components/CourseForm.jsx";
import AssignmentsList from "../components/AssignmentsList.jsx";
import {
  fetchCourseForEdit,
  saveCourseDetails,
} from "../services/editCourseService.js";
import { lecturers, semesters } from "../services/mockData.js";

const demoCourse = {
  course_code: "CS101",
  title: "מבוא להנדסת תוכנה",
  description: "קורס מבוא לתכנון ולפיתוח מערכות תוכנה.",
  semester: semesters[0],
  lecturer_id: lecturers[0]?.id,
  ta_ids: [],
  syllabus_url: "",
};

function CourseEditDemo() {
  const [updatedCourse, setUpdatedCourse] = useState(null);

  return (
    <section className="page">
      <h1>עריכת פרטי קורס</h1>
      <p>תצוגת דוגמה. השינויים זמניים ויימחקו ברענון.</p>

      <CourseForm initialData={demoCourse} onSubmit={setUpdatedCourse} isEditing />

      {updatedCourse && (
        <p role="status">
          פרטי הקורס עודכנו בתצוגה: {updatedCourse.title} (
          <bdi>{updatedCourse.course_code}</bdi>).
        </p>
      )}
    </section>
  );
}

function ConnectedCourseEditor({ courseId, accessToken }) {
  const [course, setCourse] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    const controller = new AbortController();

    fetchCourseForEdit(courseId, accessToken, { signal: controller.signal })
      .then((loadedCourse) => {
        if (!controller.signal.aborted) {
          setCourse(loadedCourse);
        }
      })
      .catch((loadError) => {
        if (!controller.signal.aborted) {
          setError(loadError.message);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      });

    return () => controller.abort();
  }, [courseId, accessToken]);

  async function handleSave(values) {
    setIsSaving(true);
    setError("");
    setSaved(false);

    try {
      const updatedCourse = await saveCourseDetails(courseId, accessToken, values);
      setCourse(updatedCourse);
      setSaved(true);
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <section className="page">
      <h1>עריכת פרטי קורס</h1>
      {isLoading && <p role="status">טוען את פרטי הקורס…</p>}
      {error && <p role="alert">{error}</p>}
      {saved && <p role="status">פרטי הקורס נשמרו.</p>}

      {course && <CourseTopics courseId={courseId} accessToken={accessToken} editable />}
      {course && <CourseMaterialUpload courseId={courseId} accessToken={accessToken} />}
      {course && <AssignmentsList courseId={courseId} accessToken={accessToken} canCreate />}
      {course && (
        <CourseForm
          initialData={course}
          onSubmit={handleSave}
          isLoading={isSaving}
          isEditing
          detailsOnly
        />
      )}
    </section>
  );
}

export default function EditCoursePage({ accessToken }) {
  const { courseId } = useParams();

  if (!courseId) {
    return <CourseEditDemo />;
  }

  if (!accessToken) {
    return (
      <section className="page">
        <h1>עריכת פרטי קורס</h1>
        <p>יש להתחבר כדי לערוך קורס.</p>
      </section>
    );
  }

  return (
    <ConnectedCourseEditor
      key={courseId}
      courseId={courseId}
      accessToken={accessToken}
    />
  );
}

