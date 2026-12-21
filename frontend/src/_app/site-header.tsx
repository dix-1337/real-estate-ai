"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback } from "react";

import { profilePaths } from "@/_pages/identity/profile-paths";
import { useSessionNavigation } from "@/_pages/identity/session-navigation";
import type { components } from "@/shared/api/schema";
import { Icon } from "@/shared/ui/icon";

export function SiteHeader({ role }: { role?: components["schemas"]["AccountProfile"]["role"] }) {
  const path = usePathname();
  const client = useQueryClient();
  useSessionNavigation(useCallback(() => client.clear(), [client]));
  const nav = [["/catalog", "Каталог"]];
  if (role === "client") nav.push(["/account/favorites", "Избранное"], ["/account/requests", "Заявки"]);
  if (role === "admin") nav.push(["/admin", "Управление"], ["/admin/requests", "Заявки"]);
  return (
    <header className="topbar">
      <div className="shell flex flex-wrap items-center gap-x-6 gap-y-3 py-4">
        <Link href="/" className="wordmark" aria-label="Real Estate AI">
          <span className="brand-icon"><Icon name="home" size={22} /></span>
          <span>Real Estate <b>AI</b></span>
        </Link>
        <nav className="primary-nav" aria-label="Основное меню">
          {nav.map(([href, name]) => <Link key={href} href={href} prefetch={false}
            aria-current={path === href ? "page" : undefined}>{name}</Link>)}
          <Link className="ai-link" href="/assistant" prefetch={false}
            aria-current={path === "/assistant" ? "page" : undefined}>
            <Icon name="ai" size={17} /> AI-консультант
          </Link>
        </nav>
        <div className="ml-auto flex items-center gap-4 text-sm">
          {!role && path !== "/register" && <Link className="hidden sm:inline" href="/register">Регистрация</Link>}
          <Link className="btn btn-dark" href={role ? profilePaths[role] : "/login"} prefetch={false}>
            <Icon name="person" size={17} />{role ? "Профиль" : "Войти"}
          </Link>
        </div>
      </div>
    </header>
  );
}
