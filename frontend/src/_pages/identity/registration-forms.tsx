"use client";

import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { registerClient, resendVerification, verifyEmail } from "@/shared/api/identity-client";

import {
  emailSchema, guestCsrf, guestRequestError, passwordSchema, useEmailToken, useHydrated,
} from "./guest-forms";

const consentVersion = "local-demo-v1";

function requestError(error: unknown) {
  return guestRequestError(error, "Проверьте пароль. Если ссылка недействительна, запросите новое письмо.");
}

export function RegistrationForm() {
  const hydrated = useHydrated();
  const [accepted, setAccepted] = useState(false);
  const form = useForm({
    defaultValues: { email: "", password: "", consent: false },
  });

  const submit = form.handleSubmit(async (input) => {
    const email = emailSchema.safeParse(input.email);
    if (!email.success || !passwordSchema.safeParse(input.password).success || !input.consent) {
      form.setError("root", { message: "Введите Email и пароль и подтвердите согласие." });
      return;
    }
    try {
      await registerClient({
        email: email.data,
        password: input.password,
        consent_version: consentVersion,
        consent_accepted: true,
      }, await guestCsrf());
      setAccepted(true);
    } catch (error) {
      form.setError("root", { message: requestError(error) });
    } finally {
      form.resetField("password");
    }
  });

  if (accepted) {
    return <p role="status">Запрос принят. Если для адреса требуется подтверждение, проверьте почту.</p>;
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
        <label className="grid gap-1">
          Пароль
          <input className="rounded border p-2" type="password" autoComplete="new-password"
            maxLength={512} aria-describedby="registration-password-help"
            {...form.register("password")} />
        </label>
        <p id="registration-password-help" className="text-sm">От 15 до 128 символов.</p>
        <label className="flex items-start gap-2">
          <input className="mt-1" type="checkbox" {...form.register("consent")} />
          <span>
            Я согласен на обработку Email и данных аккаунта для регистрации,
            подтверждения адреса и входа в локальную демонстрацию Real Estate AI.
            Я использую синтетические данные.
          </span>
        </label>
        {form.formState.errors.root && <p role="alert">{form.formState.errors.root.message}</p>}
        <button className="rounded border px-4 py-2">Зарегистрироваться</button>
      </fieldset>
      <noscript>Для регистрации нужен JavaScript.</noscript>
    </form>
  );
}

export function ResendVerificationForm() {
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
      await resendVerification({ email: email.data }, await guestCsrf());
      setAccepted(true);
    } catch (error) {
      form.setError("root", { message: requestError(error) });
    }
  });

  if (accepted) {
    return <p role="status">Запрос принят. Если для адреса требуется подтверждение, проверьте почту.</p>;
  }

  return (
    <form method="post" onSubmit={submit} noValidate>
      <fieldset className="grid gap-4"
        disabled={!hydrated || !form.formState.isReady || form.formState.isSubmitting}>
        <label className="grid gap-1">
          Email для повторной отправки
          <input className="rounded border p-2" autoComplete="username" inputMode="email"
            maxLength={1024} {...form.register("email")} />
        </label>
        {form.formState.errors.root && <p role="alert">{form.formState.errors.root.message}</p>}
        <button className="rounded border px-4 py-2">Запросить новое письмо</button>
      </fieldset>
    </form>
  );
}

export function VerifyEmailForm() {
  const hydrated = useHydrated();
  const { token, hasToken } = useEmailToken();
  const [verified, setVerified] = useState(false);
  const form = useForm({ defaultValues: { password: "" } });

  const submit = form.handleSubmit(async (input) => {
    if (!token.current || !passwordSchema.safeParse(input.password).success) {
      form.setError("root", { message: "Откройте ссылку из письма и введите пароль." });
      return;
    }
    try {
      await verifyEmail({ token: token.current, password: input.password }, await guestCsrf());
      token.current = "";
      setVerified(true);
    } catch (error) {
      form.setError("root", { message: requestError(error) });
    } finally {
      form.resetField("password");
    }
  });

  if (verified) {
    return (
      <div className="grid gap-4">
        <p role="status">Email подтверждён.</p>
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
            Пароль, заданный при регистрации
            <input className="rounded border p-2" type="password" autoComplete="current-password"
              maxLength={512} {...form.register("password")} />
          </label>
          {form.formState.errors.root && <p role="alert">{form.formState.errors.root.message}</p>}
          <button className="rounded border px-4 py-2">Подтвердить Email</button>
        </fieldset>
        <noscript>Для подтверждения нужен JavaScript.</noscript>
      </form>
      <Link className="underline" href="/register#resend">Запросить новое письмо</Link>
    </>
  );
}
