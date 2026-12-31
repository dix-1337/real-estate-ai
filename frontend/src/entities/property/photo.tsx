"use client";

import Image from "next/image";
import { useState } from "react";

import { Icon } from "@/shared/ui/icon";
import { useHydrated } from "@/shared/ui/use-hydrated";
import { photo, type Listing } from "./info";

export function PropertyPhoto({ src, alt, eager = false }: { src: string; alt: string; eager?: boolean }) {
  const [unavailable, setUnavailable] = useState(false);
  if (unavailable) {
    return alt
      ? <span className="photo-missing"><Icon name="home" size={32} /> Фото недоступно</span>
      : <span className="photo-missing" role="img" aria-label="Фото недоступно" title="Фото недоступно">
        <Icon name="home" size={24} />
      </span>;
  }
  return <Image unoptimized fill src={src} alt={alt} loading={eager ? "eager" : "lazy"}
        onError={() => setUnavailable(true)} />;
}

export function Gallery({ item }: { item: Listing }) {
  const hydrated = useHydrated();
  const [selected, select] = useState(item.photos[0]);
  return <div className="gallery" role="group" aria-label="Фотографии объекта">
    <div className="gallery-main">
      <PropertyPhoto key={selected} src={photo(item, selected)} alt={item.title} eager />
    </div>
    <div className="thumbs">
      {item.photos.map((id, i) => <button key={id} type="button" disabled={!hydrated} aria-pressed={selected === id}
        aria-label={"Фото " + (i + 1)} onClick={() => select(id)}>
        <PropertyPhoto src={photo(item, id)} alt="" />
      </button>)}
    </div>
  </div>;
}
