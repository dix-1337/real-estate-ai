"use client";

import Image from "next/image";
import { useState } from "react";

import { Icon } from "@/shared/ui/icon";
import { photo, type Listing } from "./info";

export function PropertyPhoto({ src, alt }: { src: string; alt: string }) {
  const [unavailable, setUnavailable] = useState(false);
  return unavailable
    ? <span className="photo-missing"><Icon name="home" size={32} /> Фото недоступно</span>
    : <Image unoptimized fill src={src} alt={alt} onError={() => setUnavailable(true)} />;
}

export function Gallery({ item }: { item: Listing }) {
  const [selected, select] = useState(item.photos[0]);
  return <div>
    <div className="gallery-main">
      <PropertyPhoto key={selected} src={photo(item, selected)} alt={item.title} />
    </div>
    <div className="thumbs">
      {item.photos.map((id, i) => <button key={id} type="button" aria-pressed={selected === id}
        aria-label={"Фото " + (i + 1)} onClick={() => select(id)}>
        <PropertyPhoto src={photo(item, id)} alt="" />
      </button>)}
    </div>
  </div>;
}
