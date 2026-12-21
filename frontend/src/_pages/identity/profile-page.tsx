import { redirect } from "next/navigation";

import { ApiError } from "@/shared/api/get-json";
import type { components } from "@/shared/api/schema";
import { getServerAccount } from "@/shared/api/server";

import { LogoutButton } from "./logout-button";
import { ChangeEmailForm, ChangePasswordForm, ProfileEditor } from "./profile-forms";
import { profilePaths } from "./profile-paths";

type Role = components["schemas"]["AccountProfile"]["role"];

export async function ProfilePage({ role }: { role: Role }) {
  let profile: components["schemas"]["AccountProfile"];
  try {
    profile = await getServerAccount();
  } catch (error) {
    if (error instanceof ApiError && "status" in error.failure && error.failure.status === 401) {
      redirect("/login");
    }
    return <main id="main-content" tabIndex={-1} className="shell public-main">
      <p className="empty" role="alert">Профиль временно недоступен.</p>
    </main>;
  }
  if (profile.role !== role) redirect(profilePaths[profile.role]);

  return (
    <main id="main-content" tabIndex={-1} className="shell public-main profile">
      <header className="profile-header">
        <h1 className="heading">Профиль</h1>
        <p>Подтверждённый Email<span>{profile.email}</span></p>
        <LogoutButton accountId={profile.id} />
      </header>
      <div className="profile-settings">
        <ProfileEditor profile={profile} />
        <ChangePasswordForm accountId={profile.id} />
        <ChangeEmailForm accountId={profile.id} />
      </div>
    </main>
  );
}
