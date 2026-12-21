import { ConfirmEmailForm } from "@/_pages/identity/profile-forms";

export default function ConfirmEmailPage() {
  return (
    <main id="main-content" tabIndex={-1} className="mx-auto grid max-w-md gap-4 p-8">
      <h1 className="text-2xl font-semibold">Подтверждение нового Email</h1>
      <p>Войдите в аккаунт, из которого запросили смену Email, и подтвердите новый адрес.</p>
      <ConfirmEmailForm />
    </main>
  );
}
