import type { components } from "@/shared/api/schema";

export type Listing = components["schemas"]["Listing"];
export type Account = components["schemas"]["AccountProfile"];
export type Managed = components["schemas"]["ManagedListing"];
export type Viewing = components["schemas"]["Viewing"];
export const districts: Listing["district"][] = [
  "Заводской", "Ленинский", "Московский", "Октябрьский", "Партизанский",
  "Первомайский", "Советский", "Фрунзенский", "Центральный",
];
export const types = { apartment: "Квартира", house: "Дом", room: "Комната" };
export const deals = { sale: "Продажа", rent: "Аренда" };
export const demoPhotos = { first: 10, last: 73, perListing: 9 } as const;
export const statusLabels = {
  draft: "Черновик", active: "Опубликован", inactive: "Снят с публикации",
  sold: "Продан", rented: "Сдан", archived: "В архиве",
};
export const viewingLabels = {
  new: "Новая", in_progress: "В работе", completed: "Завершена", cancelled: "Отменена",
};
export const features = {
  furnished: "Мебель", pets: "Можно с животными", balcony: "Балкон", parking: "Парковка",
} as const;
export type Feature = keyof typeof features;
export function price(item: Listing) {
  return item.price.toLocaleString("ru-RU") + " BYN" + (item.deal === "rent" ? "/мес." : "");
}
export function measures(item: Listing) {
  return [
    types[item.kind],
    item.kind !== "room" && item.rooms + " комн.",
    item.area.toLocaleString("ru-RU") + " м²",
    item.floor ? item.floor + (item.floors ? "/" + item.floors : "") + " эт." : null,
  ].filter(Boolean).join(" · ");
}
export function photo(item: Listing, id: number) {
  return "/api/v1/properties/" + item.id + "/photos/" + id;
}
