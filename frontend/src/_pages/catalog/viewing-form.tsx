"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import type { Account, Viewing } from "@/entities/property/info";
import { change, messageFor } from "@/shared/api/actions";
import type { components } from "@/shared/api/schema";
import { Icon } from "@/shared/ui/icon";
import { useHydrated } from "@/shared/ui/use-hydrated";

const maxNameLength = 100;
const contact = z.object({
  contact_name: z.string().trim().min(1).refine(name => [...name].length <= maxNameLength),
  email: z.email({ pattern: z.regexes.html5Email }).max(254),
  phone: z.union([z.literal(""), z.string().regex(/^\+[1-9][0-9]{7,14}$/)]),
  note: z.string().trim().max(600),
});

export function ViewingForm({ propertyId, account }: { propertyId: string; account: Account | null }) {
  const hydrated = useHydrated();
  const [receipt, setReceipt] = useState<Viewing>();
  const last = useRef<{ key: string; payload: string } | null>(null);
  const fullName = [account?.first_name, account?.last_name].filter(Boolean).join(" ");
  const { register, handleSubmit, formState: { isReady, isSubmitting, errors }, setError } =
    useForm<z.input<typeof contact>>({
      defaultValues: {
        contact_name: [...fullName].length <= maxNameLength ? fullName : account?.first_name ?? "",
        email: account?.email ?? "", phone: account?.phone ?? "", note: "",
      },
    });

  async function send(input: z.input<typeof contact>) {
    const parsed = contact.safeParse(input);
    if (!parsed.success) {
      setError("root", { message: "Проверьте имя, email и телефон в формате +375291234567." });
      return;
    }
    const payload = JSON.stringify(parsed.data);
    if (last.current?.payload !== payload) last.current = { payload, key: crypto.randomUUID() };
    const body: components["schemas"]["ViewingCreate"] = {
      ...parsed.data, phone: parsed.data.phone || null, note: parsed.data.note || null,
      idempotency_key: last.current.key, property_id: propertyId,
    };
    try {
      const response = await change(account?.id ?? null, "/api/v1/requests/viewings", body);
      setReceipt(await response.json());
    } catch (error) {
      setError("root", { message: messageFor(error) });
    }
  }

  if (receipt) return <div className="notice" role="status">
    <strong><Icon name="check" /> Заявка принята</strong>
    <p>Сотрудник свяжется с вами для согласования времени.</p>
    {account && <Link className="text-link" prefetch={false} href="/account/requests">Мои заявки</Link>}
  </div>;
  return <form className="form-grid viewing-form" method="post" onSubmit={handleSubmit(send)}>
    <h2>Заявка на просмотр</h2>
    <p className="muted text-sm">Время согласуем с вами отдельно. Для демо укажите вымышленные контакты.</p>
    <fieldset className="form-grid min-w-0" disabled={!hydrated || !isReady || isSubmitting}>
      <label>Имя<input required maxLength={maxNameLength} autoComplete="given-name" {...register("contact_name")} /></label>
      <label>Email<input type="email" required maxLength={254} autoComplete="email" {...register("email")} /></label>
      <label>Телефон, если удобно<input type="tel" placeholder="+375…" maxLength={16} {...register("phone")} /></label>
      <label>Пожелания<textarea placeholder="Например, в будни после 18 часов"
        rows={2} maxLength={600} {...register("note")} /></label>
      {errors.root && <p role="alert">{errors.root.message}</p>}
      <button className="btn btn-primary">
        {isSubmitting ? "Отправляем…" : "Оставить заявку"}
      </button>
    </fieldset>
    <noscript>Для отправки заявки нужен JavaScript.</noscript>
  </form>;
}
