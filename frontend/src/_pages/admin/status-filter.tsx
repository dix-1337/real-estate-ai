import Link from "next/link";

export type ListParams = Promise<{ page?: string; status?: string }>;

export async function listQuery(params: ListParams) {
  const { page, status } = await params;
  const query = new URLSearchParams();
  if (page) query.set("page", page);
  if (status) query.set("status", status);
  return query;
}

export function StatusFilter({ labels, current, base }: {
  labels: Record<string, string>; current: string | null; base: string;
}) {
  return <nav className="status-nav" aria-label="Фильтр по статусу">
    <Link href={base} aria-current={current ? undefined : "page"}>Все</Link>
    {Object.entries(labels).map(([v, name]) =>
      <Link key={v} href={base + "?status=" + v} aria-current={v === current ? "page" : undefined}>
        {name}
      </Link>)}
  </nav>;
}
