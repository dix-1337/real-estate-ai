import { z } from "zod";

import { Assistant } from "@/_pages/assistant";
import { currentAccount, getServerJson } from "@/shared/api/server";

import "./chat.css";

export const metadata = { title: "AI-консультант · Real Estate AI" };

export default async function Page({ searchParams }: {
  searchParams: Promise<{ property?: string | string[] }>;
}) {
  const propertyId = z.uuid().safeParse((await searchParams).property).data;
  const [account, config, property] = await Promise.all([
    currentAccount(),
    getServerJson("/api/v1/assistant/config").catch(() => null),
    propertyId ? getServerJson("/api/v1/properties/{property_id}", {
      params: { property_id: propertyId },
    }).catch(() => null) : null,
  ]);

  return <Assistant key={(account?.id ?? "guest") + (propertyId ?? "")}
    accountId={account?.id ?? null} client={account?.role === "client"}
    config={config} propertyId={propertyId} propertyTitle={property?.title} />;
}
