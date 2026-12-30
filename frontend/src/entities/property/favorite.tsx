"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { change, messageFor } from "@/shared/api/actions";
import { getJson } from "@/shared/api/get-json";
import { Icon } from "@/shared/ui/icon";

export const favoritesKey = (id: string) => ["favorites", id] as const;
export function useFavorites(id: string) {
  return useQuery({
    queryKey: favoritesKey(id),
    queryFn: () => getJson("/api/v1/account/favorites"),
    staleTime: 15_000,
    retry: false,
  });
}

export function FavoriteButton({ id, clientId, label = false }: {
  id: string; clientId?: string | null; label?: boolean;
}) {
  if (clientId === null) return null;
  if (!clientId) return <Link className={label ? "btn btn-light" : "heart"}
    href="/login" aria-label="Войдите, чтобы добавить в избранное">
    <Icon name="heart" />{label && "Войти и сохранить"}
  </Link>;
  return <Toggle id={id} account={clientId} label={label} />;
}

function Toggle({ id, account, label }: { id: string; account: string; label: boolean }) {
  const query = useQueryClient();
  const saved = useFavorites(account);
  const favorite = Boolean(saved.data?.some(row => row.property_id === id));
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const title = favorite ? "Убрать из избранного" : "В избранное";

  async function toggle() {
    setPending(true);
    setError("");
    try {
      await change(account, "/api/v1/account/favorites/" + id, {}, favorite ? "DELETE" : "PUT");
      await query.invalidateQueries({ queryKey: favoritesKey(account) });
    } catch (failure) {
      setError(messageFor(failure));
    } finally {
      setPending(false);
    }
  }

  return <>
    <button className={label ? "btn btn-light" : "heart"} type="button" aria-pressed={favorite}
      aria-label={title} title={title} onClick={toggle} disabled={pending || saved.isPending || saved.isError}>
      <Icon name="heart" filled={favorite} />{label && title}
    </button>
    {(error || saved.isError) && <span role="alert" className="favorite-error">
      {error || "Не удалось загрузить избранное."}
    </span>}
  </>;
}
