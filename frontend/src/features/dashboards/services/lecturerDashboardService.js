const MOCK_LECTURER_DASHBOARD = {
    lecturerId: "mock-lecturer-1",
    lecturerName: "ד\"ר יוסי כהן",
    courses: [
      {
        id: "course-101",
        code: "CS301",
        title: "הנדסת תוכנה בעידן ה-AI",
        semester: "סמסטר א׳ תשפ״ז",
        studentsCount: 48,
        averageGrade: 87.4,
        submissionRate: 92,
      },
      {
        id: "course-102",
        code: "CS204",
        title: "מבני נתונים ואלגוריתמים",
        semester: "סמסטר א׳ תשפ״ז",
        studentsCount: 64,
        averageGrade: 81.2,
        submissionRate: 85,
      },
      {
        id: "course-103",
        code: "CS410",
        title: "מערכות הפעלה",
        semester: "סמסטר א׳ תשפ״ז",
        studentsCount: 35,
        averageGrade: 84.9,
        submissionRate: 78,
      },
    ],
  };
  
  export async function getLecturerDashboardData(lecturerId = "mock-lecturer-1") {
    try {
      const response = await fetch(`/api/lecturers/${lecturerId}/dashboard`);
      if (!response.ok) {
        throw new Error("Backend endpoint not ready yet");
      }
      return await response.json();
    } catch {
      // Fallback to Sprint 1 mock data until backend API is connected
      return new Promise((resolve) => {
        setTimeout(() => resolve(MOCK_LECTURER_DASHBOARD), 200);
      });
    }
  }