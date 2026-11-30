import type { ReactNode } from "react";

import { ru } from "@/shared/i18n/ru";

export default function PublicLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <>
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-4 focus:z-10 focus:rounded-md focus:bg-card focus:px-4 focus:py-2 focus:outline-2 focus:outline-accent"
      >
        {ru.skipToContent}
      </a>
      <header className="border-b border-foreground/10">
        <div className="mx-auto max-w-5xl px-4 py-5 font-semibold sm:px-8">
          {ru.brand}
        </div>
      </header>
      <main id="main-content" tabIndex={-1} className="mx-auto max-w-5xl px-4 py-14 sm:px-8 sm:py-20 lg:py-28">
        {children}
      </main>
    </>
  );
}
