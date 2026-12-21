import Link from "next/link";
import { notFound } from "next/navigation";

import { ViewingForm } from "@/_pages/catalog/viewing-form";
import { FavoriteButton } from "@/entities/property/favorite";
import { deals, features, measures, price, type Feature } from "@/entities/property/info";
import { Gallery } from "@/entities/property/photo";
import { ApiError } from "@/shared/api/get-json";
import { currentAccount, getServerJson } from "@/shared/api/server";
import { Icon } from "@/shared/ui/icon";

export default async function Details({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[\da-f-]{36}$/i.test(id)) notFound();
  const [account, item] = await Promise.all([
    currentAccount(),
    getServerJson("/api/v1/properties/{property_id}", { params: { property_id: id } })
      .catch(error => {
        if (error instanceof ApiError && "status" in error.failure && [404, 422].includes(error.failure.status))
          notFound();
        return null;
      }),
  ]);
  if (!item) return <p className="empty">Не удалось загрузить объявление. Попробуйте позже.</p>;
  const mayApply = !account || account.role === "client";
  return <>
    <Link href="/catalog" className="text-link">← В каталог</Link>
    <div className="detail-layout">
      <article className="min-w-0">
        <Gallery item={item} />
        <h1 className="heading mt-6">{item.title}</h1>
        <p className="location mt-2"><Icon name="pin" />Минск, {item.district} район, {item.address}</p>
        <p className="my-5 leading-7 whitespace-pre-line">{item.description}</p>
        <dl className="facts">
          {(Object.keys(features) as Feature[]).map(key =>
            key === "pets" && item.deal !== "rent" ? null :
            <div key={key}><dt>{features[key]}</dt>
              <dd>{item[key] == null ? "Нет данных" : item[key] ? "Да" : "Нет"}</dd>
            </div>)}
        </dl>
        <p className="muted mt-6 text-sm">Демонстрационное объявление. Адрес и фотографии условны.</p>
      </article>
      <aside className="panel stack">
        <p className="eyebrow">{deals[item.deal]}</p>
        <p className="heading">{price(item)}</p>
        <p>{measures(item)}</p>
        <FavoriteButton label id={item.id} clientId={mayApply ? account?.id : null} />
        <Link className="btn btn-soft" href={"/assistant?property=" + item.id}>
          <Icon name="ai" />Спросить об объекте
        </Link>
        {mayApply && <ViewingForm key={id} propertyId={item.id} account={account} />}
      </aside>
    </div>
  </>;
}
