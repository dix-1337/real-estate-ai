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

const extras = {
  balcony: "Балкон", furnished: "С мебелью", parking: "Парковка", pets: "Можно с животными",
};

export function Filters({ compact = false, values = {}, invalid = false }: {
  compact?: boolean; values?: Search; invalid?: boolean;
}) {
  const applied = ["price_min", "rooms", "area_min", "area_max", ...Object.keys(extras)]
    .filter(key => values[key]).length;
  const numberField = (key: string, title: string, placeholder: string, step = 1) =>
    <label key={key}>{title}
      <input type="number" inputMode={step === 1 ? "numeric" : "decimal"} min={1} max={step === 1 ? 999999999 : 10000} step={step}
        name={key} placeholder={placeholder} defaultValue={values[key]} />
    </label>;
  return <form action="/catalog" className={compact ? "quick-search" : "filters"} method="get"
    aria-label="Поиск жилья">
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
    {numberField("price_max", "Цена до, BYN", "Любая цена")}
    {!compact && <>
      <details className="advanced" open={invalid}>
        <summary>
          <Icon name="sliders" size={18} />Ещё фильтры{applied > 0 && " (" + applied + ")"}
          <Icon name="chevron" size={16} />
        </summary>
        <div className="more-fields">
          <label>Комнаты
            <select name="rooms" defaultValue={values.rooms}>
              <option value="">Любое число</option>
              {Array.from({ length: 30 }, (_, i) => <option key={i}>{i + 1}</option>)}
            </select>
          </label>
          {numberField("price_min", "Цена от, BYN", "От")}
          {numberField("area_min", "Площадь от, м²", "От", 0.1)}
          {numberField("area_max", "Площадь до, м²", "До", 0.1)}
          <div className="filter-extras">
            {Object.entries(extras).map(([key, title]) =>
              <label key={key} className="check"><input type="checkbox" name={key} value="true"
                defaultChecked={values[key] === "true"} />{title}</label>)}
          </div>
        </div>
      </details>
      <label className="sort-field"><span className="sr-only">Сортировка</span>
        <select name="sort" defaultValue={values.sort}>
          <option value="new">Сначала новые</option>
          <option value="price_asc">Дешевле</option>
          <option value="price_desc">Дороже</option>
          <option value="area_desc">Просторнее</option>
        </select>
      </label>
      <a href="/catalog" className="text-link filter-reset">Сбросить</a>
    </>}
    <button type="submit" className="btn btn-primary"><Icon name="search" />Найти жильё</button>
  </form>;
}
