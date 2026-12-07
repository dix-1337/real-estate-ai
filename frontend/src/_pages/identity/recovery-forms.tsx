"use client";

import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { forgotPassword, resetPassword } from "@/shared/api/identity-client";

import {
  emailSchema, guestCsrf, guestRequestError, passwordSchema, useEmailToken, useHydrated,
} from "./guest-forms";

const invalidLink = "Ссылка недействительна. Запросите новое письмо.";

export function ForgotPasswordForm() {
  const hydrated = useHydrated();
  const [accepted, setAccepted] = useState(false);
  const form = useForm({ defaultValues: { email: "" } });

  const submit = form.handleSubmit(async (input) => {
    const email = emailSchema.safeParse(input.email);
    if (!email.success) {
      form.setError("root", { message: "Введите Email." });
      return;
    }
    try {
      await forgotPassword({ email: email.data }, await guestCsrf());
      setAccepted(true);
    } catch (error) {
      form.setError("root", { message: guestRequestError(error, invalidLink) });
    }
  });

  if (accepted) {
    return <p role="status">Если для этого адреса доступно восстановление, письмо придёт на почту.</p>;
  }

  return (
    <form method="post" onSubmit={submit} noValidate>
      <fieldset className="grid gap-4"
        disabled={!hydrated || !form.formState.isReady || form.formState.isSubmitting}>
        <label className="grid gap-1">
          Email
          <input className="rounded border p-2" autoComplete="username" inputMode="email"
            maxLength={1024} {...form.register("email")} />
        </label>
        {form.formState.errors.root && <p role="alert">{form.formState.errors.root.message}</p>}
        <button className="rounded border px-4 py-2">Запросить ссылку</button>
      </fieldset>
      <noscript>Для восстановления пароля нужен JavaScript.</noscript>
    </form>
  );
}

export function ResetPasswordForm() {
  const hydrated = useHydrated();
  const { token, hasToken } = useEmailToken();
  const [completed, setCompleted] = useState(false);
  const form = useForm({ defaultValues: { password: "" } });

  const submit = form.handleSubmit(async (input) => {
    if (!token.current || !passwordSchema.safeParse(input.password).success) {
      form.setError("root", { message: "Откройте ссылку из письма и введите новый пароль." });
      return;
    }
    try {
      await resetPassword({ token: token.current, new_password: input.password }, await guestCsrf());
      token.current = "";
      setCompleted(true);
    } catch (error) {
      form.setError("root", { message: guestRequestError(error, invalidLink) });
    } finally {
      form.resetField("password");
    }
  });

  if (completed) {
    return (
      <div className="grid gap-4">
        <p role="status">Пароль изменён. Войдите с новым паролем.</p>
        <Link className="underline" href="/login">Войти</Link>
      </div>
    );
  }

  return (
    <>
      {hasToken === false && <p role="alert">Откройте ссылку из письма или запросите новую.</p>}
      <form method="post" onSubmit={submit} noValidate>
        <fieldset className="grid gap-4"
          disabled={!hydrated || !hasToken || !form.formState.isReady || form.formState.isSubmitting}>
          <label className="grid gap-1">
            Новый пароль
            <input className="rounded border p-2" type="password" autoComplete="new-password"
              maxLength={512} aria-describedby="new-password-help" {...form.register("password")} />
          </label>
          <p id="new-password-help" className="text-sm">
            От 15 до 128 символов. Выберите пароль, отличный от прежнего.
          </p>
          {form.formState.errors.root && <p role="alert">{form.formState.errors.root.message}</p>}
          <button className="rounded border px-4 py-2">Изменить пароль</button>
        </fieldset>
        <noscript>Для сброса пароля нужен JavaScript.</noscript>
      </form>
      <Link className="underline" href="/forgot-password">Запросить новое письмо</Link>
    </>
  );
}
