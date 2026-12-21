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
  const [account, data] = await Promise.all([
    currentAccount(), getServerJson("/api/v1/properties", { query }).catch((failure: ApiError) =>
      "status" in failure.failure && failure.failure.status === 422 ? "invalid" as const : null),
  ]);
  return <>
    <div className="section-head">
      <h1 className="heading">Каталог жилья</h1>
      <Link href="/assistant" className="text-link"><Icon name="ai" />Подбор с AI</Link>
    </div>
    <Filters key={query.toString()} values={Object.fromEntries(query)} />
    {data === "invalid" ? <p className="empty" role="alert">
      Проверьте диапазоны цены и площади. Условия для животных относятся только к аренде.
    </p> : !data ? <p className="empty">Каталог временно недоступен. Попробуйте позже.</p> : <>
      <p className="result-count">Найдено объектов — <b>{data.total}</b> · Демо</p>
      {data.items.length ?
        <div className="listing-grid">
          {data.items.map(item => <PropertyCard key={item.id} item={item}
            clientId={account ? account.role === "client" ? account.id : null : undefined} />)}
        </div> : <div className="empty">
          <h2>Нет объявлений по вашему запросу</h2>
          <Link className="text-link" href="/catalog">Показать все объекты</Link>
        </div>}
      <Pager base="/catalog" query={query} page={data.page} total={data.total} size={data.size} />
    </>}
  </>;
}
