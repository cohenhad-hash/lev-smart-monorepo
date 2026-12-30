const LECTURER_DASHBOARD_ROUTE = "/lecturer-dashboard";

export function getRoleDestination(role, lecturerDashboardAvailable = false) {
  switch (role) {
    case "student":
      return "/student-dashboard";
    case "admin":
      return "/register";
    case "lecturer":
      return lecturerDashboardAvailable ? LECTURER_DASHBOARD_ROUTE : "/";
    default:
      return "/";
  }
}

export function getRoleRedirectNotice(role, lecturerDashboardAvailable = false) {
  if (role === "lecturer" && !lecturerDashboardAvailable) {
    return "לוח הבקרה למרצה עדיין לא ממוזג בסביבה זו";
  }
  return "";
}
