import { ResetPasswordForm } from "@/_pages/identity/recovery-forms";

export default function ResetPasswordPage() {
  return (
    <main id="main-content" tabIndex={-1} className="mx-auto grid max-w-md gap-4 p-8">
      <h1 className="text-2xl font-semibold">Новый пароль</h1>
      <ResetPasswordForm />
    </main>
  );
}
