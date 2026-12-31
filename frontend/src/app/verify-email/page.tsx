import { AccessPage } from "@/_pages/identity/access-page";
import { VerifyEmailForm } from "@/_pages/identity/registration-forms";

export const metadata = { title: "Подтверждение Email · Real Estate AI" };

export default function VerifyEmailPage() {
  return (
    <AccessPage title="Подтверждение Email">
      <VerifyEmailForm />
    </AccessPage>
  );
}
