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
      <div className="shell masthead">
        <Link href="/" className="wordmark" aria-label="Real Estate AI">
          <svg width="32" height="34" viewBox="0 0 32 34" fill="currentColor" aria-hidden="true">
            <path d="M0 16 14 9v18L0 34zm18-16 14 7v27l-14-7z" />
          </svg>
          Real Estate AI
        </Link>
        <nav className="primary-nav" aria-label="Основное меню">
          {nav.map(([href, name]) => <Link key={href} href={href} prefetch={false}
            aria-current={path === href ? "page" : undefined}>{name}</Link>)}
          <Link className="ai-link" href="/assistant" prefetch={false} aria-label="AI-консультант"
            aria-current={path === "/assistant" ? "page" : undefined}>
            AI-<span>консультант</span><span className="short-name">подбор</span>
          </Link>
        </nav>
        <div className="account-nav">
          {!role && path !== "/register" && <Link className="register-link" href="/register">Регистрация</Link>}
          <Link className="btn btn-light" href={role ? profilePaths[role] : "/login"} prefetch={false}
            aria-current={path === (role ? profilePaths[role] : "/login") ? "page" : undefined}>
            <Icon name="person" size={18} />{role ? "Профиль" : "Войти"}
          </Link>
        </div>
      </div>
    </header>
  );
}
