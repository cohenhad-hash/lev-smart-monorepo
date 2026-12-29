export const ROLES = Object.freeze({
  USER: "user",
  STUDENT: "student",
  LECTURER: "lecturer",
  ADMIN: "admin",
});

export const PERMISSIONS = Object.freeze({
  MANAGE_ROLES: "roles:manage",
  CREATE_COURSES: "courses:create",
  VIEW_COURSES: "courses:view",
  EDIT_COURSES: "courses:edit",
  MANAGE_STUDENTS: "students:manage",
  VIEW_STUDENT_DASHBOARD: "dashboard:student:view",
  EDIT_PROFILE: "profile:edit",
  USE_AI: "ai:use",
  VIEW_CLASS_ANALYTICS: "analytics:view_class",
});

const allPermissions = Object.freeze(Object.values(PERMISSIONS));

export const ROLE_PERMISSIONS = Object.freeze({
  [ROLES.USER]: Object.freeze([
    PERMISSIONS.EDIT_PROFILE,
    PERMISSIONS.USE_AI,
  ]),
  [ROLES.STUDENT]: Object.freeze([
    PERMISSIONS.VIEW_COURSES,
    PERMISSIONS.VIEW_STUDENT_DASHBOARD,
    PERMISSIONS.EDIT_PROFILE,
    PERMISSIONS.USE_AI,
  ]),
  [ROLES.LECTURER]: Object.freeze([
    PERMISSIONS.CREATE_COURSES,
    PERMISSIONS.VIEW_COURSES,
    PERMISSIONS.EDIT_COURSES,
    PERMISSIONS.MANAGE_STUDENTS,
    PERMISSIONS.EDIT_PROFILE,
    PERMISSIONS.USE_AI,
    PERMISSIONS.VIEW_CLASS_ANALYTICS,
  ]),
  [ROLES.ADMIN]: allPermissions,
});

export function hasPermission(role, permission) {
  return Boolean(
    typeof role === "string" &&
      typeof permission === "string" &&
      Object.hasOwn(ROLE_PERMISSIONS, role) &&
      ROLE_PERMISSIONS[role]?.includes(permission),
  );
}

export function hasAnyPermission(role, permissions) {
  return Array.isArray(permissions) &&
    permissions.some((permission) => hasPermission(role, permission));
}

export function getCurrentUserRole() {
  if (typeof window === "undefined") return null;

  try {
    const storedUser = window.sessionStorage.getItem("lev_smart_user");
    if (!storedUser) return null;

    const user = JSON.parse(storedUser);
    return typeof user?.role === "string" &&
      Object.hasOwn(ROLE_PERMISSIONS, user.role)
      ? user.role
      : null;
  } catch {
    return null;
  }
}
