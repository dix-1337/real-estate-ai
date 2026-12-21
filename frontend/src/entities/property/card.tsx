import Link from "next/link";

import { Icon } from "@/shared/ui/icon";
import { FavoriteButton } from "./favorite";
import { deals, measures, photo, price, type Listing } from "./info";
import { PropertyPhoto } from "./photo";

export function PropertyCard({ item, clientId }: { item: Listing; clientId?: string | null }) {
  return <article className="listing-card">
    <Link href={"/properties/" + item.id} prefetch={false}>
      <div className="cover">
        <PropertyPhoto src={photo(item, item.photos[0])} alt={item.title} />
        <span className="deal-label">{deals[item.deal]}</span>
      </div>
      <div className="listing-copy">
        <p className="card-price">{price(item)}</p>
        <h3>{measures(item)}</h3>
        <p className="location"><Icon name="pin" size={16} />{item.address}</p>
        <p className="district">{item.district} район</p>
      </div>
    </Link>
    <FavoriteButton id={item.id} clientId={clientId} />
  </article>;
}
