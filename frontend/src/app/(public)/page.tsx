import { HomePage } from "@/_pages/home";
import { currentAccount, getServerJson } from "@/shared/api/server";

export default async function Page() {
  const [account, health, listings] = await Promise.all([
    currentAccount(),
    getServerJson("/api/v1/health/ready").catch(() => undefined),
    getServerJson("/api/v1/properties", { query: new URLSearchParams({ size: "6" }) })
      .catch(() => undefined),
  ]);
  return <HomePage initiallyReady={health?.status === "ready"} items={listings?.items}
    clientId={account ? account.role === "client" ? account.id : null : undefined} />;
}
