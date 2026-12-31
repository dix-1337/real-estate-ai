import Link from "next/link";

export default function MissingListing() {
  return <div className="empty">
    <h1 className="heading">Объект недоступен</h1>
    <Link className="text-link" href="/catalog">Вернуться в каталог</Link>
  </div>;
}
