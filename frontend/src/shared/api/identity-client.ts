import type { paths } from "./schema";

type Bootstrap = paths["/api/v1/auth/bootstrap"]["post"];
type Login = paths["/api/v1/auth/login"]["post"];
type Logout = paths["/api/v1/auth/logout"]["post"];
type SessionContext = Bootstrap["responses"][200]["content"]["application/json"];
type LoginBody = Login["requestBody"]["content"]["application/json"];
type LogoutBody = Logout["requestBody"]["content"]["application/json"];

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
