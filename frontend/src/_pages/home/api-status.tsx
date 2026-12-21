"use client";

import { useState } from "react";

import { getJson } from "@/shared/api/get-json";
import { ru } from "@/shared/i18n/ru";

type Status = "ready" | "unavailable" | "loading";

export function ApiStatus({ initiallyReady }: { initiallyReady: boolean }) {
  const [status, setStatus] = useState<Status>(initiallyReady ? "ready" : "unavailable");

  async function refresh() {
    setStatus("loading");
    try {
      const health = await getJson("/api/v1/health/ready");
      setStatus(health?.status === "ready" ? "ready" : "unavailable");
    } catch {
      setStatus("unavailable");
    }
  }

  const text = ru.home.api;
  return (
    <div className="flex flex-wrap gap-3">
      <p role="status">{text[status]}</p>
      <button
        className="font-medium underline underline-offset-4 disabled:opacity-60"
        disabled={status === "loading"}
        onClick={refresh}
        type="button"
      >
        {text.refresh}
      </button>
    </div>
  );
}
