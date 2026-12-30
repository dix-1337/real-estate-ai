import Link from "next/link";

import { Icon } from "@/shared/ui/icon";
import { FavoriteButton } from "./favorite";
import { deals, photo, price, types, type Listing } from "./info";
import { PropertyPhoto } from "./photo";

export function PropertyCard({ item, clientId, heading: Heading = "h2", catalogQuery }: {
  item: Listing; clientId?: string | null; heading?: "h2" | "h3"; catalogQuery?: Record<string, string>;
}) {
  return <article className="listing-card">
    <Link href={{ pathname: "/properties/" + item.id, query: catalogQuery }} prefetch={false}>
      <div className="cover">
        <PropertyPhoto src={photo(item, item.photos[0])} alt={item.title} />
      </div>
      <div className="listing-copy">
        <div className="listing-heading">
          <Heading className="listing-type">{types[item.kind]} <span>· {deals[item.deal]}</span></Heading>
          <p className="card-price">{price(item)}</p>
        </div>
        <p className="location">{item.address} · {item.district} район</p>
        <ul className="listing-facts">
          <li><Icon name="area" size={17} />{item.area.toLocaleString("ru-RU")} м²</li>
          {item.kind !== "room" && <li><Icon name="rooms" size={17} />{item.rooms} комн.</li>}
          {!!item.floor && <li><Icon name="floor" size={17} />{item.floor}{item.floors && "/" + item.floors} эт.</li>}
        </ul>
      </div>
    </Link>
    <FavoriteButton id={item.id} clientId={clientId} />
  </article>;
}
