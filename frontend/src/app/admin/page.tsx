import { PropertyManager } from "@/_pages/admin/property-manager";
import { listQuery, StatusFilter, type ListParams } from "@/_pages/admin/status-filter";
import { statusLabels } from "@/entities/property/info";
import { getPrivateJson, requireAccount } from "@/shared/api/server";
import { Pager } from "@/shared/ui/pager";

export default async function Page({ searchParams }: { searchParams: ListParams }) {
  const admin = await requireAccount("admin");
  const query = await listQuery(searchParams);
  const data = await getPrivateJson("/api/v1/admin/properties", query).catch(() => null);
  return <main id="main-content" tabIndex={-1} className="shell public-main">
    <h1 className="heading">Управление объектами</h1>
    <StatusFilter labels={statusLabels} current={query.get("status")} base="/admin" />
    {data ? <>
      <PropertyManager items={data.items} adminId={admin.id} />
      <Pager base="/admin" query={query} page={Number(query.get("page") || 1)} total={data.total} />
    </> : <p role="alert">Не удалось загрузить объекты.</p>}
  </main>;
}
