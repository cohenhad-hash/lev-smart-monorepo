// Mock data following the agreed API contract for Personal Grade Analytics
const MOCK_STUDENT_GRADES_DATA = {
    studentName: "אבישג מנשה",
    grades: [
      {
        id: "grade-1",
        assignmentId: "hw-101",
        courseCode: "CS204",
        courseTitle: "מבני נתונים ואלגוריתמים",
        assignmentTitle: "מטלה 1 - עצים וגרפים",
        date: "2026-10-15",
        grade: 82,
        feedback: "פתרון טוב, יש לשפר את סיבוכיות הזמן בפונקציית החיפוש.",
      },
      {
        id: "grade-2",
        assignmentId: "hw-102",
        courseCode: "CS301",
        courseTitle: "הנדסת תוכנה בעידן ה-AI",
        assignmentTitle: "תרגיל 1 - ארכיטקטורה",
        date: "2026-10-28",
        grade: 88,
        feedback: "חלוקה ברורה למודולים והגדרת API מסודרת.",
      },
      {
        id: "grade-3",
        assignmentId: "hw-103",
        courseCode: "CS410",
        courseTitle: "מערכות הפעלה",
        assignmentTitle: "מעבדה 1 - ניהול תהליכים",
        date: "2026-11-12",
        grade: 85,
        feedback: "מימוש תקין של Mutex, חסר טיפול במקרה קצה של סגירה.",
      },
      {
        id: "grade-4",
        assignmentId: "hw-104",
        courseCode: "CS204",
        courseTitle: "מבני נתונים ואלגוריתמים",
        assignmentTitle: "מטלה 2 - תכנון דינמי",
        date: "2026-11-26",
        grade: 91,
        feedback: "עבודה מצוינת! קוד נקי ומתועד היטב.",
      },
      {
        id: "grade-5",
        assignmentId: "hw-105",
        courseCode: "CS301",
        courseTitle: "הנדסת תוכנה בעידן ה-AI",
        assignmentTitle: "ספרינט 1 - MVP",
        date: "2026-12-10",
        grade: 95,
        feedback: "תצוגת UI מצוינת ועמידה מלאה בדרישות הספרינט.",
      },
    ],
  };
  
  /**
   * Simulates an async API call to fetch student grades.
   * In Backend integration phase, replace the return with fetch('/api/students/:id/grades').
   */
  export async function getStudentGradesData() {
    return new Promise((resolve) => {
      setTimeout(() => {
        resolve(MOCK_STUDENT_GRADES_DATA);
      }, 300);
    });
  }