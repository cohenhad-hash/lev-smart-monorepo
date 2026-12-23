export function getProtectedRouteRedirect(accessToken) {
  return typeof accessToken === "string" && accessToken.trim()
    ? null
    : "/login";
}
