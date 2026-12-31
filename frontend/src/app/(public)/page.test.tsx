import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import { HomePage } from "@/_pages/home";
import { SkipLink } from "@/shared/ui/skip-link";

import PublicLayout from "./layout";

afterEach(cleanup);

test("the public page exposes a main landmark and a link that skips to it", () => {
  render(
    <>
      <SkipLink />
      <PublicLayout>
        <HomePage initiallyReady />
      </PublicLayout>
    </>,
  );

  const main = screen.getByRole("main");
  expect(screen.getByRole("link", { name: "Перейти к содержанию" }).getAttribute("href"))
    .toBe(`#${main.id}`);
  expect(within(main).getByRole("heading", { level: 1, name: "Найдите свой дом в Минске" }))
    .toBeTruthy();
  expect(within(main).getByRole("region", { name: "Новые объявления" }).textContent)
    .toContain("Каталог временно недоступен.");
  expect(within(main).getByRole("button", { name: "Найти жильё" }).closest("form")
    ?.getAttribute("action")).toBe("/catalog");
  expect(within(main).getByRole("link", { name: "Подобрать с AI" })
    .getAttribute("href")).toBe("/assistant");
  expect(within(main).getByRole("status").textContent).toBe("Сервис доступен");
});
