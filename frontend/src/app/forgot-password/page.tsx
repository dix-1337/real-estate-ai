import Link from "next/link";

import { AccessPage } from "@/_pages/identity/access-page";
import { ForgotPasswordForm } from "@/_pages/identity/recovery-forms";

export const metadata = { title: "Восстановление пароля · Real Estate AI" };

export default function ForgotPasswordPage() {
  return (
    <AccessPage title="Восстановление пароля">
      <p className="muted">Укажите Email аккаунта, чтобы получить ссылку для смены пароля.</p>
      <ForgotPasswordForm />
      <Link className="text-link" href="/login">Вернуться ко входу</Link>
    </AccessPage>
  );
}
