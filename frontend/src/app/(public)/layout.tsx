import type { ReactNode } from "react";

import { ru } from "@/shared/i18n/ru";

export default function PublicLayout({ children }: Readonly<{ children: ReactNode }>) {
  return <>
    <a href="#main-content"
      className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-4 focus:z-10 focus:bg-card focus:p-3">
      {ru.skipToContent}
    </a>
    <main id="main-content" tabIndex={-1} className="shell public-main">{children}</main>
  </>;
}
