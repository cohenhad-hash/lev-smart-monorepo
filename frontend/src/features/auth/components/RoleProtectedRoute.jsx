import { getCurrentUserRole, hasPermission } from "../permissions.js";

export default function RoleProtectedRoute({
  requiredPermission,
  unauthorizedFallback = <p role="alert">אין הרשאה לצפות בעמוד זה.</p>,
  children,
}) {
  return hasPermission(getCurrentUserRole(), requiredPermission)
    ? children
    : unauthorizedFallback;
}
