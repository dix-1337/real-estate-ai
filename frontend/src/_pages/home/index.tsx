import Image from "next/image";
import Link from "next/link";

import { PropertyCard } from "@/entities/property/card";
import type { Listing } from "@/entities/property/info";
import { ru } from "@/shared/i18n/ru";
import { Icon } from "@/shared/ui/icon";
import { Filters } from "../catalog/filters";
import { ApiStatus } from "./api-status";
import cover from "./panorama.webp";

export function HomePage({ initiallyReady, items, clientId }: {
  initiallyReady: boolean; items?: Listing[]; clientId?: string | null;
}) {
  return <>
    <div className="hero">
      <Image src={cover} unoptimized fill alt="" loading="eager" fetchPriority="high" />
      <div className="shell hero-content">
        <div className="hero-copy">
          <h1>{ru.home.titleStart} <br />{ru.home.titleEnd} <em>{ru.home.city}</em></h1>
          <p>Покупка и долгосрочная аренда жилья</p>
          <Link href="/assistant" className="btn btn-primary hero-link">
            Подобрать с AI <Icon name="diagonal" size={22} />
          </Link>
        </div>
        <Filters compact />
      </div>
    </div>
    <section aria-labelledby="fresh" className="shell new-listings">
      <div className="section-head">
        <h2 id="fresh">Новые объявления</h2>
        <Link href="/catalog" className="text-link">Весь каталог <Icon name="arrow" size={18} /></Link>
      </div>
      {items?.length ? <div className="listing-grid">
        {items.map(item => <PropertyCard key={item.id} item={item} clientId={clientId} heading="h3" />)}
      </div> : <p className="empty">{items ? "Опубликованных объявлений пока нет." : "Каталог временно недоступен."}</p>}
    </section>
    <footer className="shell demo-foot">
      <span>Демо · Объявления и фотографии вымышлены.</span>
      <ApiStatus initiallyReady={initiallyReady} />
    </footer>
  </>;
}
