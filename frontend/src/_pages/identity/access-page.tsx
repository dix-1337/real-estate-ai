import type { ReactNode } from "react";

export function AccessPage({ title, children }: { title: string; children: ReactNode }) {
  return <main id="main-content" tabIndex={-1} className="access">
    <div className="access-content">
      <h1 className="heading">{title}</h1>
      {children}
    </div>
  </main>;
}
