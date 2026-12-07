import type { paths } from "./schema";

type Bootstrap = paths["/api/v1/auth/bootstrap"]["post"];
type Login = paths["/api/v1/auth/login"]["post"];
type Logout = paths["/api/v1/auth/logout"]["post"];
type SessionContext = Bootstrap["responses"][200]["content"]["application/json"];
type LoginBody = Login["requestBody"]["content"]["application/json"];
type LogoutBody = Logout["requestBody"]["content"]["application/json"];
type Register = paths["/api/v1/auth/register"]["post"];
type Resend = paths["/api/v1/auth/resend-verification"]["post"];
type Verify = paths["/api/v1/auth/verify-email"]["post"];
type ForgotPassword = paths["/api/v1/auth/forgot-password"]["post"];
type ResetPassword = paths["/api/v1/auth/reset-password"]["post"];

export class IdentityRequestError extends Error {
  constructor(readonly status: number, readonly code?: string) {
    super("Identity request failed");
  }
}

async function post(path: string, body: object, csrf?: string) {
  const headers = new Headers({ "Content-Type": "application/json" });
  if (csrf) headers.set("X-CSRF-Token", csrf);
  const response = await fetch(path, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
    cache: "no-store",
    credentials: "same-origin",
    redirect: "error",
  });
  if (!response.ok) {
    const problem = await response.json().catch(() => undefined);
    throw new IdentityRequestError(response.status, problem?.code);
  }
  return response;
}

export async function bootstrap(): Promise<SessionContext> {
  const response = await post("/api/v1/auth/bootstrap", {});
  return response.json();
}

export async function login(body: LoginBody, csrf: string): Promise<SessionContext> {
  const response = await post("/api/v1/auth/login", body, csrf);
  return response.json();
}

export async function logout(csrf: string) {
  const body: LogoutBody = {};
  await post("/api/v1/auth/logout", body, csrf);
}

export async function registerClient(
  body: Register["requestBody"]["content"]["application/json"], csrf: string,
) {
  await post("/api/v1/auth/register", body, csrf);
}

export async function resendVerification(
  body: Resend["requestBody"]["content"]["application/json"], csrf: string,
) {
  await post("/api/v1/auth/resend-verification", body, csrf);
}

export async function verifyEmail(
  body: Verify["requestBody"]["content"]["application/json"], csrf: string,
) {
  await post("/api/v1/auth/verify-email", body, csrf);
}

export async function forgotPassword(
  body: ForgotPassword["requestBody"]["content"]["application/json"], csrf: string,
) {
  await post("/api/v1/auth/forgot-password", body, csrf);
}

export async function resetPassword(
  body: ResetPassword["requestBody"]["content"]["application/json"], csrf: string,
) {
  await post("/api/v1/auth/reset-password", body, csrf);
}
