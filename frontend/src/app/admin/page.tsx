import { PropertyManager } from "@/_pages/admin/property-manager";
import { listQuery, StatusFilter, type ListParams } from "@/_pages/admin/status-filter";
import { statusLabels } from "@/entities/property/info";
import { getPrivateJson, requireAccount } from "@/shared/api/server";
import { AccountUnavailable } from "@/shared/ui/account-unavailable";
import { Pager } from "@/shared/ui/pager";

export const metadata = { title: "Управление объектами · Real Estate AI" };

export default async function Page({ searchParams }: { searchParams: ListParams }) {
  const admin = await requireAccount("admin");
  if (!admin) return <AccountUnavailable />;
  const query = await listQuery(searchParams);
  const data = await getPrivateJson("/api/v1/admin/properties", query).catch(() => null);
  const filters = <StatusFilter labels={statusLabels} current={query.get("status")} base="/admin" />;
  return <main id="main-content" tabIndex={-1} className="shell public-main">
    {data ? <>
      <PropertyManager items={data.items} adminId={admin.id}>{filters}</PropertyManager>
      <Pager base="/admin" query={query} page={Number(query.get("page") || 1)} total={data.total} />
    </> : <>
      <h1 className="heading">Управление объектами</h1>
      {filters}
      <p className="empty" role="alert">Не удалось загрузить объекты.</p>
    </>}
  </main>;
}
