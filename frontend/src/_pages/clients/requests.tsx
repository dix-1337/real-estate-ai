"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { viewingLabels, type Viewing } from "@/entities/property/info";
import { change, messageFor } from "@/shared/api/actions";

export function Requests({ items, accountId, admin = false }: {
  items: Viewing[]; accountId: string; admin?: boolean;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function update(item: Viewing, status: Viewing["status"]) {
    setError("");
    setBusy(true);
    try {
      if (admin) await change(accountId, "/api/v1/admin/requests/" + item.id + "/status", { status });
      else await change(accountId, "/api/v1/account/requests/" + item.id + "/cancel");
      router.refresh();
    } catch (failure) {
      setError(messageFor(failure));
    } finally {
      setBusy(false);
    }
  }

  return <div className="request-list">
    {error && <p className="list-feedback" role="alert">{error}</p>}
    {!items.length && <div className="empty">
      <h2>Заявок пока нет</h2>
      {!admin && <Link className="text-link" href="/catalog">Найти жильё</Link>}
    </div>}
    {items.map(item => <article key={item.id} className="request-row">
      <div>
        <div className="flex flex-wrap items-center gap-3">
          <span className="record-status" data-status={item.status}>{viewingLabels[item.status]}</span>
          <time className="muted text-sm" dateTime={item.created_at}>
            {new Date(item.created_at).toLocaleString("ru-RU", {
              dateStyle: "long", timeStyle: "short", timeZone: "Europe/Minsk",
            })}
          </time>
        </div>
        <h2 className="mt-3">
          <Link className="hover:underline" href={"/properties/" + item.property_id}>
            {item.property_title}
          </Link>
        </h2>
        <p className="muted mt-2">{[item.contact_name, item.email, item.phone].filter(Boolean).join(" · ")}</p>
        {item.note && <p className="mt-2 whitespace-pre-wrap">{item.note}</p>}
      </div>
      {(item.status === "new" || item.status === "in_progress") &&
        <div className="inline-actions">
          {admin && (item.status === "new"
            ? <button className="btn btn-primary" disabled={busy}
                onClick={() => update(item, "in_progress")}>Взять в работу</button>
            : <button className="btn btn-primary" disabled={busy}
                onClick={() => update(item, "completed")}>Завершить</button>)}
          <button className="btn btn-light cancel-request" disabled={busy}
            onClick={() => update(item, "cancelled")}>Отменить заявку</button>
        </div>}
    </article>)}
  </div>;
}
