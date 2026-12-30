import "server-only";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";

import { getBackendOrigin } from "./backend-origin";
import { ApiError, getJson, type JsonGetPath } from "./get-json";

export function getServerJson<Path extends JsonGetPath>(
  path: Path, options?: { params?: Record<string, string>; query?: URLSearchParams },
) {
  return getJson(path, getBackendOrigin(), undefined, options);
}

export async function getPrivateJson<Path extends JsonGetPath>(
  path: Path, query?: URLSearchParams,
) {
  return getJson(path, getBackendOrigin(), await getAccountCookie(), { query });
}

async function getAccountCookie() {
  const secure = ["true", "1", "on", "yes", "t", "y"].includes(
    (process.env.REA_IDENTITY_SECURE ?? "").toLowerCase(),
  );
  const name = secure ? "__Host-session" : "rea_session";
  const value = (await cookies()).get(name)?.value;
  return value && /^[A-Za-z0-9_-]{43}$/.test(value) ? `${name}=${value}` : undefined;
}

export async function hasServerAccountCookie() {
  return Boolean(await getAccountCookie());
}

export async function getServerAccount() {
  return getJson("/api/v1/auth/me", getBackendOrigin(), await getAccountCookie());
}

const readAccount = cache(async () => {
  if (!await hasServerAccountCookie()) return null;
  return getServerAccount().catch((error: unknown) => {
    if (error instanceof ApiError && "status" in error.failure && error.failure.status === 401) {
      return null;
    }
    return undefined;
  });
});

export async function currentAccount() {
  return (await readAccount()) ?? null;
}

export async function requireAccount(role: "client" | "admin") {
  const account = await readAccount();
  if (account === undefined) return null;
  if (account === null) redirect("/login");
  if (account.role !== role) redirect("/");
  return account;
}
