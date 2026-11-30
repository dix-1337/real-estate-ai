import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import { HomePage } from "@/_pages/home";

import PublicLayout from "./layout";

afterEach(cleanup);

test("the public page exposes a main landmark and a link that skips to it", () => {
  render(
    <PublicLayout>
      <HomePage initiallyReady />
    </PublicLayout>,
  );

  const main = screen.getByRole("main");
  expect(screen.getByRole("link", { name: "Перейти к содержанию" }).getAttribute("href"))
    .toBe(`#${main.id}`);
  expect(within(main).getByRole("heading", { level: 1, name: "Поиск недвижимости" }))
    .toBeTruthy();
  expect(within(main).getByRole("region", { name: "Каталог готовится к запуску" }).textContent)
    .toContain("Объявления и инструменты поиска пока недоступны.");
  expect(within(main).getByRole("status").textContent).toBe("Сервис доступен");
});
