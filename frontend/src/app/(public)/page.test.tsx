import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import PublicLayout from "./layout";
import Page from "./page";

afterEach(cleanup);

test("the public page exposes a main landmark and a link that skips to it", () => {
  render(
    <PublicLayout>
      <Page />
    </PublicLayout>,
  );

  const main = screen.getByRole("main");
  expect(screen.getByRole("link", { name: "Перейти к содержанию" }).getAttribute("href"))
    .toBe(`#${main.id}`);
  expect(within(main).getByRole("heading", { level: 1, name: "Поиск недвижимости" }))
    .toBeTruthy();
  expect(within(main).getByRole("region", { name: "Каталог готовится к запуску" }).textContent)
    .toContain("Объявления и инструменты поиска пока недоступны.");
});
