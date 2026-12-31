"use client";

import { isServer, QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

import { ApiError } from "@/shared/api/get-json";

function makeBrowserClient() {
  const client = new QueryClient({
    queryCache: new QueryCache({
      onError(error, query) {
        if (!["favorites", "conversations"].includes(String(query.queryKey[0]))) return;
        if (error instanceof ApiError && "status" in error.failure &&
          [401, 403].includes(error.failure.status)) {
          client.clear();
          window.location.reload();
        }
      },
    }),
  });
  return client;
}

let browserQueryClient: QueryClient | undefined;

export function QueryProvider({ children }: Readonly<{ children: ReactNode }>) {
  const client = isServer
    ? new QueryClient()
    : (browserQueryClient ??= makeBrowserClient());

  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
