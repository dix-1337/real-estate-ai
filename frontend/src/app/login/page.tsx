import Link from "next/link";

import { LoginForm } from "@/_pages/identity/login-form";

export default function LoginPage() {
  return (
    <main className="mx-auto grid max-w-md gap-4 p-8">
      <h1 className="text-2xl font-semibold">Вход</h1>
      <LoginForm />
      <Link className="underline" href="/forgot-password">Забыли пароль?</Link>
      <Link className="underline" href="/register">Зарегистрироваться</Link>
    </main>
  );
}
