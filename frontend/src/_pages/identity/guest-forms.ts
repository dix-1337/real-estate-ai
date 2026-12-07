"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { z } from "zod";

import { bootstrap, IdentityRequestError } from "@/shared/api/identity-client";

export const emailSchema = z.string().trim().min(1).max(1024);
export const passwordSchema = z.string().min(1).max(512);
const subscribe = () => () => {};

export function useHydrated() {
  return useSyncExternalStore(subscribe, () => true, () => false);
}

export function useEmailToken() {
  const token = useRef("");
  const [hasToken, setHasToken] = useState<boolean>();

  useEffect(() => {
    const readFragment = () => {
      if (window.location.hash) {
        const fragment = window.location.hash.slice(1);
        token.current = /^[A-Za-z0-9_-]{43}$/.test(fragment) ? fragment : "";
        window.history.replaceState(window.history.state, "", window.location.pathname);
      }
      setHasToken(Boolean(token.current));
    };
    readFragment();
    window.addEventListener("hashchange", readFragment);
    return () => window.removeEventListener("hashchange", readFragment);
  }, []);

  return { token, hasToken };
}

export async function guestCsrf() {
  const session = await bootstrap();
  if (session.kind !== "guest") {
    throw new IdentityRequestError(403, "ACCESS_DENIED");
  }
  return session.csrf_token;
}

export function guestRequestError(error: unknown, invalidTokenMessage: string) {
  if (error instanceof IdentityRequestError) {
    switch (error.code) {
      case "ACCESS_DENIED":
        return "Сначала выйдите из текущего аккаунта.";
      case "CSRF_FAILED":
        return "Сессия изменилась. Отправьте форму ещё раз.";
      case "VALIDATION_ERROR":
        return "Проверьте введённые данные.";
      case "WEAK_PASSWORD":
        return "Выберите пароль из 15–128 символов, который трудно угадать.";
      case "INVALID_OR_EXPIRED_TOKEN":
        return invalidTokenMessage;
      case "RATE_LIMIT_EXCEEDED":
        return "Слишком много попыток. Попробуйте позже.";
    }
  }
  return "Действие временно недоступно. Попробуйте позже.";
}
