import type { Metadata } from "next";
import type { ReactNode } from "react";

import { QueryProvider } from "@/_app/query-provider";
import { ru } from "@/shared/i18n/ru";

import "./globals.css";

export const metadata: Metadata = {
  title: ru.brand,
  description: ru.home.description,
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="ru">
      <body>
        <QueryProvider>{children}</QueryProvider>
      </body>
    </html>
  );
}
