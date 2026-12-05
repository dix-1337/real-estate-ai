import type { components } from "@/shared/api/schema";

export const profilePaths = {
  client: "/account/profile",
  agent: "/agent/profile",
  admin: "/admin/profile",
} as const satisfies Record<components["schemas"]["AccountProfile"]["role"], string>;
