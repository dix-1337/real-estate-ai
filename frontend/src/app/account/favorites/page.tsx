import { Favorites } from "@/_pages/clients/favorites";
import { requireAccount } from "@/shared/api/server";

export default async function Page() {
  const account = await requireAccount("client");
  return <main className="shell public-main">
    <h1 className="heading mb-6">Избранное</h1>
    <Favorites clientId={account.id} />
  </main>;
}
