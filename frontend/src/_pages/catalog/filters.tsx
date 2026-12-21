import Link from "next/link";

import { deals, districts, types } from "@/entities/property/info";
import { Icon } from "@/shared/ui/icon";

export type Search = Record<string, string | undefined>;
const allowed = [
  "deal", "kind", "district", "price_min", "price_max", "rooms", "area_min", "area_max",
  "balcony", "parking", "furnished", "pets", "sort", "page",
];

export function queryOf(params: Record<string, string | string[] | undefined>) {
  const query = new URLSearchParams();
  for (const key of allowed) {
    const value = params[key];
    if (typeof value === "string" && value.trim()) query.set(key, value.trim());
  }
  return query;
}

export function Filters({ compact = false, values = {} }: { compact?: boolean; values?: Search }) {
  const numberField = (key: string, title: string, placeholder: string, step = 1) =>
    <label key={key}>{title}
      <input type="number" inputMode={step === 1 ? "numeric" : "decimal"} min={1} max={step === 1 ? 999999999 : 10000} step={step}
        name={key} placeholder={placeholder} defaultValue={values[key]} />
    </label>;
  return <form action="/catalog" className={compact ? "quick-search" : "filters panel"} method="get">
    <label>Сделка
      <select name="deal" defaultValue={values.deal}>
        <option value="">Любая</option>
        {Object.entries(deals).map(([v, name]) => <option value={v} key={v}>{name}</option>)}
      </select>
      {compact && <Icon name="chevron" size={17} />}
    </label>
    <label>Тип жилья
      <select name="kind" defaultValue={values.kind}>
        <option value="">Все типы</option>
        {Object.entries(types).map(([v, name]) => <option value={v} key={v}>{name}</option>)}
      </select>
      {compact && <Icon name="chevron" size={17} />}
    </label>
    <label>Район
      <select name="district" defaultValue={values.district}>
        <option value="">Весь Минск</option>
        {districts.map(d => <option key={d}>{d}</option>)}
      </select>
      {compact && <Icon name="chevron" size={17} />}
    </label>
    {!compact && <label>Комнаты
      <select name="rooms" defaultValue={values.rooms}>
        <option value="">Любое число</option>
        {Array.from({ length: 30 }, (_, i) => <option key={i}>{i + 1}</option>)}
      </select>
    </label>}
    {!compact && numberField("price_min", "Цена от, BYN", "От")}
    {numberField("price_max", "Цена до, BYN", compact ? "Любая цена" : "Без ограничений")}
    {!compact && <>
      {numberField("area_min", "Площадь от, м²", "От", 0.1)}
      {numberField("area_max", "Площадь до, м²", "До", 0.1)}
      <div className="filter-extras">
        {Object.entries({ balcony: "Балкон", furnished: "С мебелью", parking: "Парковка",
          pets: "Можно с животными" }).map(([key, title]) =>
          <label key={key} className="check"><input type="checkbox" name={key} value="true"
            defaultChecked={values[key] === "true"} />{title}</label>)}
      </div>
      <label>Сортировка
        <select name="sort" defaultValue={values.sort}>
          <option value="new">Сначала новые</option>
          <option value="price_asc">Сначала дешевле</option>
          <option value="price_desc">Сначала дороже</option>
          <option value="area_desc">Сначала просторнее</option>
        </select>
      </label>
      <Link href="/catalog" className="text-link">Сбросить</Link>
    </>}
    <button type="submit" className="btn btn-primary"><Icon name="search" />Найти жильё</button>
  </form>;
}
