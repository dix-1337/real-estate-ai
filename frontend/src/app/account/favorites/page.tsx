import { Favorites } from "@/_pages/clients/favorites";
import { requireAccount } from "@/shared/api/server";

export const metadata = { title: "Избранное · Real Estate AI" };

export default async function Page() {
  const account = await requireAccount("client");
  return <main id="main-content" tabIndex={-1} className="shell public-main">
    <h1 className="heading mb-6">Избранное</h1>
    <Favorites clientId={account.id} />
  </main>;
}
