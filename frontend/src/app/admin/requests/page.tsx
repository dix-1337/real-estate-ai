import { listQuery, StatusFilter, type ListParams } from "@/_pages/admin/status-filter";
import { Requests } from "@/_pages/clients/requests";
import { viewingLabels } from "@/entities/property/info";
import { getPrivateJson, requireAccount } from "@/shared/api/server";
import { Pager } from "@/shared/ui/pager";

export default async function Page({ searchParams }: { searchParams: ListParams }) {
  const admin = await requireAccount("admin");
  const query = await listQuery(searchParams);
  const data = await getPrivateJson("/api/v1/admin/requests", query).catch(() => null);
  return <main id="main-content" tabIndex={-1} className="shell public-main">
    <h1 className="heading">Заявки на просмотр</h1>
    <StatusFilter labels={viewingLabels} current={query.get("status")} base="/admin/requests" />
    {data ? <>
      <Requests admin accountId={admin.id} items={data.items} />
      <Pager base="/admin/requests" query={query} page={Number(query.get("page") || 1)} total={data.total} />
    </> : <p role="alert">Не удалось загрузить заявки.</p>}
  </main>;
}
