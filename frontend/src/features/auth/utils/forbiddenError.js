const DEFAULT_FORBIDDEN_MESSAGE =
  "אין לך הרשאה לבצע פעולה זו. אם לדעתך זו טעות, פנה/י למנהל המערכת.";

function getErrorDetail(data) {
  return data?.detail && typeof data.detail === "object" && !Array.isArray(data.detail)
    ? data.detail
    : null;
}

export function parseForbiddenError({ status, data } = {}) {
  const detail = getErrorDetail(data);
  const requiresTwoFactor =
    detail?.code === "2FA_REQUIRED" ||
    data?.code === "2FA_REQUIRED" ||
    detail?.requires_2fa === true ||
    data?.requires_2fa === true;
  const isForbidden = status === 403 && !requiresTwoFactor;
  const requiredPermission = isForbidden &&
    typeof detail?.required_permission === "string"
    ? detail.required_permission
    : null;

  return {
    isForbidden,
    message: isForbidden ? DEFAULT_FORBIDDEN_MESSAGE : "",
    requiredPermission,
  };
}
