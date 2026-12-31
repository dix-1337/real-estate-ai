import Link from "next/link";

import { Filters, queryOf } from "@/_pages/catalog/filters";
import { PropertyCard } from "@/entities/property/card";
import { ApiError } from "@/shared/api/get-json";
import { currentAccount, getServerJson } from "@/shared/api/server";
import { Icon } from "@/shared/ui/icon";
import { Pager } from "@/shared/ui/pager";

export const metadata = { title: "Каталог жилья в Минске · Real Estate AI" };

export default async function Catalog({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const query = queryOf(await searchParams);
  const filters = Object.fromEntries(query);
  const [account, data] = await Promise.all([
    currentAccount(), getServerJson("/api/v1/properties", { query }).catch((failure: ApiError) =>
      "status" in failure.failure && failure.failure.status === 422 ? "invalid" as const : null),
  ]);
  return <>
    <div className="section-head catalog-heading">
      <h1 className="heading">Каталог жилья</h1>
      <Link href="/assistant" className="text-link">Подбор с AI <Icon name="diagonal" size={18} /></Link>
    </div>
    <Filters key={query.toString()} values={filters} invalid={data === "invalid"} />
    {data === "invalid" ? <div className="empty" role="alert">
      <h2>Проверьте параметры поиска</h2>
      <p>Значения «от» не должны превышать «до». Фильтр «Можно с животными» действует только для аренды.</p>
      <Link className="text-link" href="/catalog">Сбросить фильтры</Link>
    </div> : !data ? <p role="alert" className="empty">Каталог временно недоступен. Попробуйте позже.</p> : <>
      <p className="result-count">Найдено объектов — <b>{data.total}</b> · Демо</p>
      {data.total ?
        <div className="listing-grid">
          {data.items.map(item => <PropertyCard key={item.id} item={item} catalogQuery={filters}
            clientId={account ? account.role === "client" ? account.id : null : undefined} />)}
        </div> : <div className="empty">
          <h2>Нет объявлений по вашему запросу</h2>
          <Link className="text-link" href="/catalog">Показать все объекты</Link>
        </div>}
      <Pager base="/catalog" query={query} page={data.page} total={data.total} size={data.size} />
    </>}
  </>;
}
