"use client";

import { isServer, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

let browserQueryClient: QueryClient | undefined;

export function QueryProvider({ children }: Readonly<{ children: ReactNode }>) {
  const client = isServer
    ? new QueryClient()
    : (browserQueryClient ??= new QueryClient());

  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
