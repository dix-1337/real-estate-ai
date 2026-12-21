import Link from "next/link";

export function Pager({ base, query, page, total, size = 20 }: {
  base: string; query: URLSearchParams; page: number; total: number; size?: number;
}) {
  function href(n: number) {
    const params = new URLSearchParams(query);
    params.set("page", String(n));
    return base + "?" + params;
  }
  const pages = Math.ceil(total / size);
  if (pages <= 1 && page === 1) return null;
  return <nav className="pager" aria-label="Страницы">
    {page > 1 && <Link className="btn btn-light" href={href(Math.min(page - 1, pages || 1))}>Назад</Link>}
    <span>{page} из {pages || 1}</span>
    {page < pages && <Link className="btn btn-light" href={href(page + 1)}>Дальше</Link>}
  </nav>;
}
