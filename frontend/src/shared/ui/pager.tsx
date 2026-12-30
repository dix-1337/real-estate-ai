import Link from "next/link";
import { redirect } from "next/navigation";

export function Pager({ base, query, page, total, size = 20 }: {
  base: string; query: URLSearchParams; page: number; total: number; size?: number;
}) {
  function href(n: number) {
    const params = new URLSearchParams(query);
    params.set("page", String(n));
    return base + "?" + params;
  }
  const pages = Math.max(1, Math.ceil(total / size));
  if (page > pages) redirect(href(pages));
  if (pages === 1) return null;
  return <nav className="pager" aria-label="Страницы">
    {page > 1 && <Link className="btn btn-light" href={href(page - 1)}>Назад</Link>}
    <span>{page} из {pages}</span>
    {page < pages && <Link className="btn btn-light" href={href(page + 1)}>Дальше</Link>}
  </nav>;
}
