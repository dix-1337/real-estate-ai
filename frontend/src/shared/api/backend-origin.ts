export function getBackendOrigin() {
  const url = new URL(process.env.REA_BACKEND_ORIGIN || "http://127.0.0.1:8000");
  if (
    !["http:", "https:"].includes(url.protocol) ||
    url.username ||
    url.password ||
    url.href !== url.origin + "/"
  ) {
    throw new Error("REA_BACKEND_ORIGIN must be an HTTP(S) origin");
  }
  return url.origin;
}
