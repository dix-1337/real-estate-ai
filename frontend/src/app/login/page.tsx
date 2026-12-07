import Link from "next/link";

import { LoginForm } from "@/_pages/identity/login-form";

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ changed?: string }>;
}) {
  const { changed } = await searchParams;
  return (
    <main className="mx-auto grid max-w-md gap-4 p-8">
      <h1 className="text-2xl font-semibold">Вход</h1>
      {changed === "password" && <p role="status">Пароль изменён. Войдите с новым паролем.</p>}
      {changed === "email" && <p role="status">Email подтверждён. Войдите с новым адресом.</p>}
      <LoginForm />
      <Link className="underline" href="/forgot-password">Забыли пароль?</Link>
      <Link className="underline" href="/register">Зарегистрироваться</Link>
    </main>
  );
}
