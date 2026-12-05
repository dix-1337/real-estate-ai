import Link from "next/link";

import { ru } from "@/shared/i18n/ru";
import { Card } from "@/shared/ui/card";

import { ApiStatus } from "./api-status";

export function HomePage({ initiallyReady }: { initiallyReady: boolean }) {
  const { title, description, statusTitle, statusDescription } = ru.home;

  return (
    <div className="grid items-start gap-8 md:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)] md:gap-10">
      <div>
        <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">{title}</h1>
        <p className="mt-4 max-w-lg text-lg leading-relaxed text-muted-foreground">
          {description}
        </p>
        <Link className="mt-4 inline-block underline" href="/login">Войти</Link>
      </div>
      <section aria-labelledby="status-title">
        <Card className="border-t-4 border-accent p-5 sm:p-6">
          <h2 id="status-title" className="text-lg font-semibold">{statusTitle}</h2>
          <p className="leading-relaxed text-muted-foreground">{statusDescription}</p>
          <ApiStatus initiallyReady={initiallyReady} />
        </Card>
      </section>
    </div>
  );
}
