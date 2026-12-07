import "server-only";

import { cookies } from "next/headers";

import { getBackendOrigin } from "./backend-origin";
import { getJson, type JsonGetPath } from "./get-json";

export function getServerJson<Path extends JsonGetPath>(path: Path) {
  return getJson(path, getBackendOrigin());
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
