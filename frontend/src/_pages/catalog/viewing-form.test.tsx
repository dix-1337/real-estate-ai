import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { renderToString } from "react-dom/server";
import { afterEach, expect, test, vi } from "vitest";

import type { Account } from "@/entities/property/info";
import { change } from "@/shared/api/actions";

import { ViewingForm } from "./viewing-form";

vi.mock("@/shared/api/actions", async importOriginal => ({
  ...await importOriginal<typeof import("@/shared/api/actions")>(),
  change: vi.fn(),
}));

const account: Account = {
  id: "client-id", role: "client", email: "qa!check@example.com", email_verified: true,
  first_name: "Анна", last_name: "Иванова", phone: null,
};

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

test("the server-rendered viewing form cannot submit personal data without JavaScript", () => {
  const html = renderToString(<ViewingForm propertyId="listing" account={account} />);
  const document = new DOMParser().parseFromString(html, "text/html");
  expect(document.querySelector("button")?.matches(":disabled")).toBe(true);
  expect([...new FormData(document.forms[0]).keys()]).toEqual([]);
});

test("the viewing form accepts the client's confirmed email and full name", async () => {
  vi.mocked(change).mockResolvedValue(Response.json({ id: "viewing" }));
  render(<ViewingForm propertyId="listing" account={account} />);
  fireEvent.click(screen.getByRole("button", { name: "Оставить заявку" }));
  expect((await screen.findByRole("status")).textContent).toContain("Заявка принята");
  expect(change).toHaveBeenCalledWith(account.id, "/api/v1/requests/viewings",
    expect.objectContaining({ email: account.email, contact_name: "Анна Иванова" }));
});

test("uses the given name when the full name exceeds the contact limit", async () => {
  const firstName = "А".repeat(100);
  render(<ViewingForm propertyId="listing" account={{ ...account, first_name: firstName }} />);
  expect(screen.getByRole<HTMLInputElement>("textbox", { name: "Имя" }).value).toBe(firstName);
});
