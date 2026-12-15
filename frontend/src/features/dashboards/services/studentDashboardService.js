const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

// נתוני דמה (Mock) התואמים למבנה ישות Student של צוות 1
const MOCK_STUDENT_DASHBOARD = {
  student: {
    id: "mock-student-1",
    fullName: "רוחמה עובדיה",
    email: "ruchama@jct.ac.il",
    role: "student",
    enrolledCourseIds: ["cs-101", "se-202", "db-303"],
  },
  averageGrade: 88.5,
  assignmentsProgress: {
    submitted: 14,
    total: 18,
    percentage: 78,
  },
  upcomingAssignments: [
    {
      id: "task-101",
      title: "תרגיל בית 3 – נרמול מסדי נתונים",
      courseName: "בסיסי נתונים",
      dueDate: "2026-12-03",
      status: "ממתין להגשה",
    },
    {
      id: "task-102",
      title: "מימוש רכיבי React וניתוב",
      courseName: "הנדסת תוכנה",
      dueDate: "2026-12-06",
      status: "בתהליך",
    },
    {
      id: "task-103",
      title: "מעבדה 4 – שאילתות מתקדמות",
      courseName: "מערכות מידע",
      dueDate: "2026-12-10",
      status: "לא התחיל",
    },
  ],
};

export async function getStudentDashboardData(studentId = "mock-student-1") {
  try {
    const response = await fetch(`${API_BASE_URL}/api/students/${studentId}/dashboard`);
    if (!response.ok) {
      throw new Error("Backend endpoint not ready yet");
    }
    return await response.json();
  } catch {
    // מחזיר נתוני Mock כל עוד הבקאנד המשותף בבנייה (כפי שסוכם בספרינט 1)
    return MOCK_STUDENT_DASHBOARD;
  }
}