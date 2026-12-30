import { Requests } from "@/_pages/clients/requests";
import { getPrivateJson, requireAccount } from "@/shared/api/server";
import { AccountUnavailable } from "@/shared/ui/account-unavailable";

export const metadata = { title: "Мои заявки · Real Estate AI" };

export default async function Page() {
  const account = await requireAccount("client");
  if (!account) return <AccountUnavailable />;
  const items = await getPrivateJson("/api/v1/account/requests").catch(() => null);
  return <main id="main-content" tabIndex={-1} className="shell public-main">
    <h1 className="heading mb-6">Мои заявки</h1>
    {items ? <Requests items={items} accountId={account.id} /> :
      <p className="empty" role="alert">Не удалось загрузить заявки.</p>}
  </main>;
}
