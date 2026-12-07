"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import {
  bootstrap, changeEmail, changePassword, confirmEmail, IdentityRequestError, updateProfile,
} from "@/shared/api/identity-client";
import type { components } from "@/shared/api/schema";

import { emailSchema, guestRequestError, passwordSchema, useEmailToken, useHydrated } from "./guest-forms";
import { LogoutButton } from "./logout-button";
import { changeSession, useSessionNavigation } from "./session-navigation";

type AccountProfile = components["schemas"]["AccountProfile"];
const inputClass = "rounded border p-2";
const buttonClass = "rounded border px-4 py-2";
const invalidLink = "Ссылка недействительна для этой сессии. Проверьте аккаунт и письмо.";

function useProfileMutation(accountId?: string, pendingOnly = false) {
  const query = useQueryClient();
  const csrf = useRef("");

  async function submit<T>(request: (token: string) => Promise<T>, retryable = false): Promise<T> {
    try {
      if (!csrf.current) {
        const session = await bootstrap();
        if (session.kind !== "account" || (pendingOnly && session.account !== null) ||
            (accountId && session.account?.id !== accountId)) {
          throw new IdentityRequestError(401, "AUTH_REQUIRED");
        }
        csrf.current = session.csrf_token;
      }
      return await request(csrf.current);
    } catch (error) {
      if (error instanceof IdentityRequestError && error.status === 401 &&
          error.code !== "INVALID_CREDENTIALS") {
        query.clear();
        if (accountId) changeSession("/login");
      }
      // Keep the original CSRF in memory if a reserved change may need the same session.
      if (!retryable || (error instanceof IdentityRequestError &&
          (error.code === "AUTH_REQUIRED" || error.code === "CSRF_FAILED"))) {
        csrf.current = "";
      }
      throw error;
    }
  }

  function signOut(destination: string) {
    csrf.current = "";
    query.clear();
    changeSession(destination);
  }

  return { submit, signOut };
}

function profileError(error: unknown) {
  if (error instanceof IdentityRequestError) {
    switch (error.code) {
      case "INVALID_CREDENTIALS": return "Текущий пароль неверен.";
      case "AUTH_REQUIRED": return "Войдите в аккаунт и повторите действие.";
      case "EMAIL_UNAVAILABLE": return "Этот Email уже используется. Укажите другой адрес.";
      case "STATE_CONFLICT": return "Для повтора укажите тот же новый пароль.";
    }
  }
  return guestRequestError(error, invalidLink);
}

const name = z.string().refine((value) => !/[\p{Cc}\p{Cs}]/u.test(value))
  .trim().refine((value) => [...value].length <= 100).transform((value) => value || null);
const phone = z.string().trim().refine((value) => !value || /^\+[1-9][0-9]{7,14}$/.test(value))
  .transform((value) => value || null);
const profileSchema = z.object({ first_name: name, last_name: name, phone });

function profileFields(profile: AccountProfile) {
  return {
    first_name: profile.first_name ?? "",
    last_name: profile.last_name ?? "",
    phone: profile.phone ?? "",
  };
}

export function ProfileEditor({ profile }: { profile: AccountProfile }) {
  const hydrated = useHydrated();
  const { submit } = useProfileMutation(profile.id);
  const form = useForm({ defaultValues: profileFields(profile) });
  const { dirtyFields, isDirty, isSubmitting } = form.formState;
  const [saved, setSaved] = useState(false);

  const save = form.handleSubmit(async (input) => {
    setSaved(false);
    const parsed = profileSchema.safeParse(input);
    if (!parsed.success) {
      form.setError("root", { message: "Проверьте имя, фамилию и формат телефона." });
      return;
    }
    const changes: Partial<typeof parsed.data> = {};
    for (const field of ["first_name", "last_name", "phone"] as const) {
      if (dirtyFields[field]) changes[field] = parsed.data[field];
    }
    try {
      const updated = await submit((csrf) => updateProfile(changes, csrf));
      form.reset(profileFields(updated));
      setSaved(true);
    } catch (error) {
      form.setError("root", { message: profileError(error) });
    }
  });

  return (
    <form method="post" onSubmit={save} onChange={() => setSaved(false)} noValidate>
      <fieldset className="grid gap-3" disabled={!hydrated || isSubmitting}>
        <legend className="mb-2 font-semibold">Личные данные</legend>
        <label className="grid gap-1">
          Имя
          <input className={inputClass} autoComplete="given-name" {...form.register("first_name")} />
        </label>
        <label className="grid gap-1">
          Фамилия
          <input className={inputClass} autoComplete="family-name" {...form.register("last_name")} />
        </label>
        <label className="grid gap-1">
          Телефон
          <input className={inputClass} type="tel" autoComplete="tel"
            aria-describedby="profile-phone-help" {...form.register("phone")} />
        </label>
        <p id="profile-phone-help" className="text-sm">Международный формат, например +375291234567.</p>
        {form.formState.errors.root && <p role="alert">{form.formState.errors.root.message}</p>}
        {saved && <p role="status">Изменения сохранены.</p>}
        <button className={buttonClass} disabled={!isDirty}>
          {isSubmitting ? "Сохранение…" : "Сохранить профиль"}
        </button>
      </fieldset>
    </form>
  );
}

export function ChangePasswordForm({ accountId }: { accountId?: string }) {
  const hydrated = useHydrated();
  const { submit, signOut } = useProfileMutation(accountId, accountId === undefined);
  const form = useForm({ defaultValues: { current_password: "", new_password: "" } });
  const save = form.handleSubmit(async (body) => {
    if (!passwordSchema.safeParse(body.current_password).success ||
        !passwordSchema.safeParse(body.new_password).success) {
      form.setError("root", { message: "Введите текущий и новый пароль." });
      return;
    }
    try {
      await submit((csrf) => changePassword(body, csrf), true);
      signOut("/login?changed=password");
    } catch (error) {
      form.setError("root", { message: profileError(error) });
    } finally {
      form.resetField("current_password");
      form.resetField("new_password");
    }
  });
  return (
    <form method="post" onSubmit={save} noValidate>
      <fieldset className="grid gap-3" disabled={!hydrated || form.formState.isSubmitting}>
        <legend className="mb-2 font-semibold">Изменение пароля</legend>
        <label className="grid gap-1">
          Текущий пароль
          <input className={inputClass} type="password" autoComplete="current-password"
            maxLength={512} {...form.register("current_password")} />
        </label>
        <label className="grid gap-1">
          Новый пароль
          <input className={inputClass} type="password" autoComplete="new-password"
            maxLength={512} aria-describedby="profile-password-help" {...form.register("new_password")} />
        </label>
        <p id="profile-password-help" className="text-sm">
          От 15 до 128 символов. После смены пароля войдите заново.
        </p>
        {form.formState.errors.root && <p role="alert">{form.formState.errors.root.message}</p>}
        <button className={buttonClass}>
          {form.formState.isSubmitting ? "Сохранение…" : "Изменить пароль"}
        </button>
      </fieldset>
    </form>
  );
}

export function PendingProfileActions() {
  const [pending, setPending] = useState(false);

  useEffect(() => {
    let active = true;
    bootstrap().then((session) => {
      if (active) setPending(session.kind === "account" && session.account === null);
    }).catch(() => undefined);
    return () => { active = false; };
  }, []);

  if (!pending) return null;
  return (
    <section className="grid gap-3" aria-labelledby="pending-profile-change">
      <h2 id="pending-profile-change" className="font-semibold">Незавершённое изменение аккаунта</h2>
      <p>Для смены пароля повторно введите текущий и тот же новый пароль.</p>
      <ChangePasswordForm />
      <p>Для смены Email снова откройте ссылку из письма на новом адресе.</p>
      <LogoutButton />
    </section>
  );
}

export function ChangeEmailForm({ accountId }: { accountId: string }) {
  const hydrated = useHydrated();
  const { submit } = useProfileMutation(accountId);
  const form = useForm({ defaultValues: { current_password: "", new_email: "" } });
  const [accepted, setAccepted] = useState(false);
  const save = form.handleSubmit(async (input) => {
    setAccepted(false);
    const email = emailSchema.safeParse(input.new_email);
    if (!email.success || !passwordSchema.safeParse(input.current_password).success) {
      form.setError("root", { message: "Введите новый Email и текущий пароль." });
      return;
    }
    try {
      await submit((csrf) => changeEmail({
        current_password: input.current_password, new_email: email.data,
      }, csrf));
      setAccepted(true);
    } catch (error) {
      form.setError("root", { message: profileError(error) });
    } finally {
      form.resetField("current_password");
    }
  });
  return (
    <form method="post" onSubmit={save} noValidate>
      <fieldset className="grid gap-3" disabled={!hydrated || form.formState.isSubmitting}>
        <legend className="mb-2 font-semibold">Изменение Email</legend>
        <label className="grid gap-1">
          Новый Email
          <input className={inputClass} type="email" autoComplete="email" maxLength={1024}
            {...form.register("new_email")} />
        </label>
        <label className="grid gap-1">
          Текущий пароль
          <input className={inputClass} type="password" autoComplete="current-password"
            maxLength={512} {...form.register("current_password")} />
        </label>
        {form.formState.errors.root && <p role="alert">{form.formState.errors.root.message}</p>}
        {accepted && <p role="status">Откройте письмо на новом адресе. До подтверждения действует прежний Email.</p>}
        <button className={buttonClass}>
          {form.formState.isSubmitting ? "Отправка…" : "Запросить смену Email"}
        </button>
      </fieldset>
    </form>
  );
}

export function ConfirmEmailForm() {
  const hydrated = useHydrated();
  const { token, hasToken } = useEmailToken();
  const { submit, signOut } = useProfileMutation();
  const form = useForm();
  const query = useQueryClient();
  useSessionNavigation(useCallback(() => query.clear(), [query]));

  const confirm = form.handleSubmit(async () => {
    const submittedToken = token.current;
    if (!submittedToken) return;
    try {
      await submit((csrf) => confirmEmail({ token: submittedToken }, csrf), true);
      token.current = "";
      signOut("/login?changed=email");
    } catch (error) {
      form.setError("root", { message: profileError(error) });
    }
  });
  return (
    <>
      {hasToken === false && <p role="alert">Снова откройте ссылку из письма на новом адресе.</p>}
      <form method="post" onSubmit={confirm}>
        <fieldset className="grid gap-3"
          disabled={!hydrated || !hasToken || form.formState.isSubmitting}>
          {form.formState.errors.root && <p role="alert">{form.formState.errors.root.message}</p>}
          <button className={buttonClass}>
            {form.formState.isSubmitting ? "Подтверждение…" : "Подтвердить новый Email"}
          </button>
        </fieldset>
      </form>
      <Link className="underline" href="/login">Войти</Link>
    </>
  );
}
