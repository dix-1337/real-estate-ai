import Link from "next/link";
import { notFound } from "next/navigation";

import { queryOf } from "@/_pages/catalog/filters";
import { ViewingForm } from "@/_pages/catalog/viewing-form";
import { FavoriteButton } from "@/entities/property/favorite";
import { deals, features, measures, price, type Feature } from "@/entities/property/info";
import { Gallery } from "@/entities/property/photo";
import { ApiError } from "@/shared/api/get-json";
import { currentAccount, getServerJson } from "@/shared/api/server";
import { Icon } from "@/shared/ui/icon";

export default async function Details({ params, searchParams }: {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { id } = await params;
  if (!/^[\da-f-]{36}$/i.test(id)) notFound();
  const catalog = { pathname: "/catalog", query: Object.fromEntries(queryOf(await searchParams)) };
  const [account, item] = await Promise.all([
    currentAccount(),
    getServerJson("/api/v1/properties/{property_id}", { params: { property_id: id } })
      .catch(error => {
        if (error instanceof ApiError && "status" in error.failure && [404, 422].includes(error.failure.status))
          notFound();
        return null;
      }),
  ]);
  if (!item) return <div className="empty">
    <p role="alert">Не удалось загрузить объявление. Попробуйте позже.</p>
    <Link href={catalog} className="text-link">Вернуться в каталог</Link>
  </div>;
  const mayApply = !account || account.role === "client";
  return <>
    <Link href={catalog} className="text-link back-link"><Icon name="back" size={18} />В каталог</Link>
    <article className="detail-layout">
      <header className="detail-header">
        <h1 className="heading">{item.title}</h1>
        <p className="location"><Icon name="pin" size={18} />Минск, {item.district} район, {item.address}</p>
      </header>
      <div className="price-summary">
        <div><p className="property-price">{price(item)}</p><span>{deals[item.deal]}</span></div>
        <p>{measures(item)}</p>
      </div>
      <Gallery item={item} />
      <div className="property-actions">
        <FavoriteButton label id={item.id} clientId={mayApply ? account?.id : null} />
        <Link className="btn btn-soft" href={"/assistant?property=" + item.id}>
          <Icon name="ai" />Спросить об объекте
        </Link>
      </div>
      <section className="description">
        <h2>Об объекте</h2>
        <p className="whitespace-pre-line">{item.description}</p>
        <dl className="facts">
          {(Object.keys(features) as Feature[]).map(key =>
            key === "pets" && item.deal !== "rent" ? null :
            <div key={key}><dt>{features[key]}</dt>
              <dd>{item[key] == null ? "Нет данных" : item[key] ? "Да" : "Нет"}</dd>
            </div>)}
        </dl>
        <p className="muted text-sm">Демонстрационное объявление. Адрес и фотографии условны.</p>
      </section>
      {mayApply && <aside className="viewing">
        <ViewingForm key={id} propertyId={item.id} account={account} />
      </aside>}
    </article>
  </>;
}
