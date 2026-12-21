import { VerifyEmailForm } from "@/_pages/identity/registration-forms";

export default function VerifyEmailPage() {
  return (
    <main id="main-content" tabIndex={-1} className="mx-auto grid max-w-md gap-4 p-8">
      <h1 className="text-2xl font-semibold">Подтверждение Email</h1>
      <VerifyEmailForm />
    </main>
  );
}
