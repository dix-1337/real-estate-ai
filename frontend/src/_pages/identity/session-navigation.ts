"use client";

import { useEffect } from "react";

const sessionEventKey = "rea-session-changed";

export function changeSession(destination: string) {
  try {
    localStorage.setItem(sessionEventKey, crypto.randomUUID());
  } catch {
    // Navigation still clears this tab's in-memory state when storage is disabled.
  }
  window.location.replace(destination);
}

export function useSessionNavigation(clearCache: () => void) {
  useEffect(() => {
    function refresh() {
      clearCache();
      window.location.reload();
    }
    function onStorage(event: StorageEvent) {
      if (event.key === sessionEventKey) refresh();
    }
    function onPageShow(event: PageTransitionEvent) {
      if (event.persisted) refresh();
    }

    window.addEventListener("storage", onStorage);
    window.addEventListener("pageshow", onPageShow);
    return () => {
      window.removeEventListener("storage", onStorage);
      window.removeEventListener("pageshow", onPageShow);
    };
  }, [clearCache]);
}
