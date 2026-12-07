"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useCallback, useState, useSyncExternalStore } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { bootstrap, IdentityRequestError, login } from "@/shared/api/identity-client";

import { profilePaths } from "./profile-paths";
import { changeSession, useSessionNavigation } from "./session-navigation";

const credentials = z.object({
  email: z.string().trim().min(1, "Введите Email").max(254, "Email слишком длинный"),
  password: z.string().min(1, "Введите пароль").max(512, "Пароль слишком длинный"),
});

const subscribeToHydration = () => () => {};
const clientHydrated = () => true;
const serverHydrated = () => false;

export function LoginForm() {
  const hydrated = useSyncExternalStore(subscribeToHydration, clientHydrated, serverHydrated);
  const query = useQueryClient();
  useSessionNavigation(useCallback(() => query.clear(), [query]));
  const { register, handleSubmit, setError, resetField, formState } = useForm<
    z.infer<typeof credentials>
  >();
  const { errors, isSubmitting } = formState;
  const [needsVerification, setNeedsVerification] = useState(false);

  async function submit(input: z.infer<typeof credentials>) {
    setNeedsVerification(false);
    const parsed = credentials.safeParse(input);
    if (!parsed.success) {
      for (const issue of parsed.error.issues) {
        const field = issue.path[0];
        if (field === "email" || field === "password") setError(field, { message: issue.message });
      }
      return;
    }
    try {
      const current = await bootstrap();
      const session = await login(parsed.data, current.csrf_token);
      if (!session.account) throw new Error("Missing session account");
      query.clear();
      changeSession(profilePaths[session.account.role]);
    } catch (error) {
      let message = "Вход временно недоступен. Попробуйте позже.";
      if (error instanceof IdentityRequestError) {
        if (error.status === 401) {
          query.clear();
          message = "Неверный Email или пароль.";
        }
        if (error.status === 403) message = "Сессия изменилась. Отправьте форму ещё раз.";
        if (error.code === "EMAIL_NOT_VERIFIED") {
          message = "Подтвердите Email по ссылке из письма.";
          setNeedsVerification(true);
        }
        if (error.code === "ACCOUNT_BLOCKED") message = "Аккаунт заблокирован.";
        if (error.status === 422) message = "Проверьте формат Email.";
        if (error.status === 429) message = "Слишком много попыток. Попробуйте позже.";
      }
      resetField("password");
      setError("root", { message });
    }
  }

  return (
    <form method="post" onSubmit={handleSubmit(submit)} noValidate>
      <fieldset className="grid gap-4" disabled={!hydrated}>
        <label className="grid gap-1">
          Email
          <input className="rounded border p-2" autoComplete="username" inputMode="email"
            maxLength={1024} aria-invalid={!!errors.email} {...register("email")} />
        </label>
        {errors.email && <p role="alert">{errors.email.message}</p>}
        <label className="grid gap-1">
          Пароль
          <input className="rounded border p-2" type="password" autoComplete="current-password"
            maxLength={512} aria-invalid={!!errors.password} {...register("password")} />
        </label>
        {errors.password && <p role="alert">{errors.password.message}</p>}
        {errors.root && <p role="alert">{errors.root.message}</p>}
        {needsVerification && (
          <Link className="underline" href="/register#resend">Запросить новое письмо</Link>
        )}
        <button className="rounded border px-4 py-2" disabled={isSubmitting}>
          {isSubmitting ? "Вход…" : "Войти"}
        </button>
      </fieldset>
      <noscript>Для входа нужен JavaScript.</noscript>
    </form>
  );
}
