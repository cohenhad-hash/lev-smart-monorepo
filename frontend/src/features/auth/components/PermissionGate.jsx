import { getCurrentUserRole, hasPermission } from "../permissions.js";

export default function PermissionGate({
  permission,
  fallback = null,
  children,
}) {
  return hasPermission(getCurrentUserRole(), permission) ? children : fallback;
}
