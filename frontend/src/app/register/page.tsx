import Link from "next/link";

import { RegistrationForm, ResendVerificationForm } from "@/_pages/identity/registration-forms";

export default function RegisterPage() {
  return (
    <main id="main-content" tabIndex={-1} className="mx-auto grid max-w-md gap-6 p-8">
      <h1 className="text-2xl font-semibold">Регистрация</h1>
      <RegistrationForm />
      <section id="resend" className="grid gap-4 border-t pt-6">
        <h2 className="text-lg font-semibold">Подтверждение Email</h2>
        <ResendVerificationForm />
      </section>
      <Link className="underline" href="/login">Войти</Link>
    </main>
  );
}
