"use client";

import Link from "next/link";

import { PropertyCard } from "@/entities/property/card";
import { FavoriteButton, useFavorites } from "@/entities/property/favorite";

export function Favorites({ clientId }: { clientId: string }) {
  const { data, isPending, isError } = useFavorites(clientId);
  if (isPending) return <p className="loading-state" role="status">Загружаем избранное…</p>;
  if (isError) return <p className="empty" role="alert">Избранное временно недоступно. Попробуйте позже.</p>;
  if (!data.length) return <div className="empty">
    <h2>Вы пока ничего не сохранили</h2>
    <p className="muted">Нажмите на сердце рядом с объявлением, чтобы вернуться к нему позже.</p>
    <Link className="btn btn-primary" href="/catalog">К объявлениям</Link>
  </div>;
  return <div className="listing-grid">
    {data.map(({ property_id, listing }) => listing
      ? <PropertyCard key={property_id} item={listing} clientId={clientId} />
      : <div key={property_id} className="empty">
          <h2>Объект недоступен</h2>
          <FavoriteButton id={property_id} clientId={clientId} label />
        </div>)}
  </div>;
}
