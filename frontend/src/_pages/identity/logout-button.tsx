"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useState } from "react";

import { bootstrap, IdentityRequestError, logout } from "@/shared/api/identity-client";

import { changeSession, useSessionNavigation } from "./session-navigation";

export function LogoutButton({ accountId }: { accountId?: string }) {
  const query = useQueryClient();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  useSessionNavigation(useCallback(() => query.clear(), [query]));

  async function submit() {
    setPending(true);
    setError("");
    try {
      const initial = await bootstrap();
      // Check again if the browser's cookie changed while a guest response was in flight.
      const current = initial.kind === "guest" ? await bootstrap() : initial;
      if (accountId && current.account && current.account.id !== accountId) {
        query.clear();
        window.location.reload();
        return;
      }
      if (current.kind === "account") await logout(current.csrf_token);
      query.clear();
      changeSession("/login");
    } catch (failure) {
      if (failure instanceof IdentityRequestError && failure.status === 401) {
        query.clear();
        changeSession("/login");
        return;
      }
      setError("Не удалось выйти. Попробуйте ещё раз.");
      setPending(false);
    }
  }

  return (
    <>
      <button type="button" className="rounded border px-4 py-2" onClick={submit} disabled={pending}>
        {pending ? "Выход…" : "Выйти"}
      </button>
      {error && <p role="alert">{error}</p>}
    </>
  );
}
