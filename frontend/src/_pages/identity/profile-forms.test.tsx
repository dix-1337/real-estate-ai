import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { bootstrap, updateProfile } from "@/shared/api/identity-client";
import type { components } from "@/shared/api/schema";

import { ProfileEditor } from "./profile-forms";

vi.mock("@/shared/api/identity-client", async (importOriginal) => ({
  ...await importOriginal<typeof import("@/shared/api/identity-client")>(),
  bootstrap: vi.fn(),
  updateProfile: vi.fn(),
}));

const profile: components["schemas"]["AccountProfile"] = {
  id: "client-id",
  email: "component@example.com",
  email_verified: true,
  role: "client",
  first_name: "Анна",
  last_name: "Мельник",
  phone: "+375291234567",
};

function renderEditor() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ProfileEditor profile={profile} />
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

test("clearing a field sends null and omits the untouched fields", async () => {
  vi.mocked(bootstrap).mockResolvedValue({ kind: "account", account: profile, csrf_token: "csrf" });
  vi.mocked(updateProfile).mockResolvedValue({ ...profile, last_name: null });
  renderEditor();
  const lastName = screen.getByRole<HTMLInputElement>("textbox", { name: "Фамилия" });
  fireEvent.change(lastName, { target: { value: "" } });
  fireEvent.click(screen.getByRole("button", { name: "Сохранить профиль" }));
  await waitFor(() => expect(updateProfile).toHaveBeenCalledWith({ last_name: null }, "csrf"));
  expect((await screen.findByRole("status")).textContent).toBe("Изменения сохранены.");
  expect(screen.getByRole<HTMLInputElement>("textbox", { name: "Телефон" }).value).toBe(profile.phone);
});

test("an invalid phone is reported before starting the mutation", async () => {
  renderEditor();
  fireEvent.change(screen.getByRole("textbox", { name: "Телефон" }), { target: { value: "invalid" } });
  fireEvent.click(screen.getByRole("button", { name: "Сохранить профиль" }));
  expect((await screen.findByRole("alert")).textContent).toContain("формат телефона");
  expect(bootstrap).not.toHaveBeenCalled();
  expect(updateProfile).not.toHaveBeenCalled();
});
