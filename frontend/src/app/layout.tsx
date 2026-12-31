import type { Metadata } from "next";
import type { ReactNode } from "react";

import { QueryProvider } from "@/_app/query-provider";
import { SiteHeader } from "@/_app/site-header";
import { currentAccount } from "@/shared/api/server";
import { ru } from "@/shared/i18n/ru";
import { SkipLink } from "@/shared/ui/skip-link";

import "./globals.css";

export const metadata: Metadata = {
  title: ru.brand,
  description: ru.home.description,
  robots: { index: false, follow: false },
};

export default async function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  const account = await currentAccount();
  return (
    <html lang="ru">
      <body>
        <QueryProvider>
          <SkipLink />
          <SiteHeader role={account?.role} />
          {children}
        </QueryProvider>
      </body>
    </html>
  );
}
