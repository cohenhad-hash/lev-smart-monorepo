import { getCurrentUserRole, hasPermission } from "../permissions.js";
import AccessDeniedPage from "../pages/AccessDeniedPage.jsx";

export default function RoleProtectedRoute({
  requiredPermission,
  unauthorizedFallback = <AccessDeniedPage />,
  children,
}) {
  return hasPermission(getCurrentUserRole(), requiredPermission)
    ? children
    : unauthorizedFallback;
}
