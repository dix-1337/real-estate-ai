import Link from "next/link";

import { ForgotPasswordForm } from "@/_pages/identity/recovery-forms";

export default function ForgotPasswordPage() {
  return (
    <main className="mx-auto grid max-w-md gap-4 p-8">
      <h1 className="text-2xl font-semibold">Восстановление пароля</h1>
      <ForgotPasswordForm />
      <Link className="underline" href="/login">Вернуться ко входу</Link>
    </main>
  );
}
