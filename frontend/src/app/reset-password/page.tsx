import { AccessPage } from "@/_pages/identity/access-page";
import { ResetPasswordForm } from "@/_pages/identity/recovery-forms";

export const metadata = { title: "Новый пароль · Real Estate AI" };

export default function ResetPasswordPage() {
  return (
    <AccessPage title="Новый пароль">
      <ResetPasswordForm />
    </AccessPage>
  );
}
