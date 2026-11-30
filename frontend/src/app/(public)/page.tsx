import { HomePage } from "@/_pages/home";
import { ApiError } from "@/shared/api/get-json";
import { getServerJson } from "@/shared/api/server";

export default async function Page() {
  let initiallyReady = false;
  try {
    const health = await getServerJson("/api/v1/health/ready");
    initiallyReady = health?.status === "ready";
  } catch (error) {
    if (!(error instanceof ApiError)) throw error;
  }

  return <HomePage initiallyReady={initiallyReady} />;
}
