import { AccessPage } from "@/_pages/identity/access-page";
import { ConfirmEmailForm } from "@/_pages/identity/profile-forms";

export const metadata = { title: "Подтверждение нового Email · Real Estate AI" };

export default function ConfirmEmailPage() {
  return (
    <AccessPage title="Подтверждение нового Email">
      <p>Войдите в аккаунт, из которого запросили смену Email, и подтвердите новый адрес.</p>
      <ConfirmEmailForm />
    </AccessPage>
  );
}
