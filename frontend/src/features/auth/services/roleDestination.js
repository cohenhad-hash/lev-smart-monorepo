const LECTURER_DASHBOARD_ROUTE = "/lecturer-dashboard";

export function getRoleDestination(role) {
  switch (role) {
    case "student":
      return "/student-dashboard";
    case "admin":
      return "/register";
    case "lecturer":
      return LECTURER_DASHBOARD_ROUTE;
    default:
      return "/";
  }
}
