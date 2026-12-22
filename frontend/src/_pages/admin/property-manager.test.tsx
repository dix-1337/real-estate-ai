import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { PropertyManager } from "./property-manager";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
HTMLDialogElement.prototype.showModal ??= function () { this.open = true; };
afterEach(cleanup);

test("offers only current photos in a new draft and limits the selection to nine", () => {
  render(<PropertyManager adminId="admin" items={[]}>{null}</PropertyManager>);
  fireEvent.click(screen.getByRole("button", { name: "Добавить объект" }));
  const choices = screen.getAllByRole<HTMLButtonElement>("button", { name: /^Фото / });
  expect(choices).toHaveLength(64);
  expect(choices[0].ariaLabel).toBe("Фото 10");
  expect(choices.at(-1)?.ariaLabel).toBe("Фото 73");
  expect(choices.filter(button => button.ariaPressed === "true")).toHaveLength(3);
  for (const button of choices.slice(0, 6)) fireEvent.click(button);
  expect(choices[6].disabled).toBe(true);
  fireEvent.click(choices[0]);
  expect(choices[6].disabled).toBe(false);
});

test("keeps attached legacy images selectable during edits", () => {
  render(<PropertyManager adminId="admin" items={[{
    id: "listing", title: "Квартира", description: "Демо", address: "ул. Тихая, 1",
    kind: "apartment", deal: "rent", district: "Центральный", price: 1450, rooms: 2, area: 50,
    status: "draft", version: 1, photos: [1, 73],
  }]}>{null}</PropertyManager>);
  fireEvent.click(screen.getByRole("button", { name: "Изменить" }));
  const legacy = screen.getByRole("button", { name: "Фото 1" });
  expect(legacy.ariaPressed).toBe("true");
  fireEvent.click(legacy);
  expect(legacy.ariaPressed).toBe("false");
  expect(screen.getByRole("button", { name: "Фото 73" }).textContent).toBe("1");
});
