import Link from "next/link";

import { AccessPage } from "@/_pages/identity/access-page";
import { RegistrationForm, ResendVerificationForm } from "@/_pages/identity/registration-forms";

export const metadata = { title: "Регистрация · Real Estate AI" };

export default function RegisterPage() {
  return (
    <AccessPage title="Регистрация">
      <RegistrationForm />
      <section id="resend" className="resend">
        <h2 className="text-lg font-semibold">Подтверждение Email</h2>
        <ResendVerificationForm />
      </section>
      <p className="access-links">Уже есть аккаунт? <Link className="text-link" href="/login">Войти</Link></p>
    </AccessPage>
  );
}
