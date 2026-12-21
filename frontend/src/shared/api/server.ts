import "server-only";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";

import { getBackendOrigin } from "./backend-origin";
import { getJson, type JsonGetPath } from "./get-json";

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

export const currentAccount = cache(async () => {
  if (!await hasServerAccountCookie()) return null;
  return getServerAccount().catch(() => null);
});

export async function requireAccount(role: "client" | "admin") {
  const account = await currentAccount();
  if (!account) redirect("/login");
  if (account.role !== role) redirect("/");
  return account;
}
