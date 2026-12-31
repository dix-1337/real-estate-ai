import Link from "next/link";

import { AccessPage } from "@/_pages/identity/access-page";
import { LoginForm } from "@/_pages/identity/login-form";
import { PendingProfileActions } from "@/_pages/identity/profile-forms";
import { hasServerAccountCookie } from "@/shared/api/server";

export const metadata = { title: "Вход · Real Estate AI" };

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ changed?: string }>;
}) {
  const { changed } = await searchParams;
  const checkPendingChange = await hasServerAccountCookie();
  return (
    <AccessPage title="Вход">
      {changed === "password" && <p role="status">Пароль изменён. Войдите с новым паролем.</p>}
      {changed === "email" && <p role="status">Email подтверждён. Войдите с новым адресом.</p>}
      {checkPendingChange && <PendingProfileActions />}
      <LoginForm />
      <div className="access-links">
        <Link className="text-link" href="/forgot-password">Забыли пароль?</Link>
        <Link className="text-link" href="/register">Зарегистрироваться</Link>
      </div>
    </AccessPage>
  );
}
