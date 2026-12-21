import { expect, test, type Page } from "@playwright/test";

async function fits(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
}

test("keyboard users can skip navigation and reach both home search paths", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Перейти к содержанию" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Подобрать с AI" })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByLabel("Сделка")).toBeFocused();
});

test("mobile search keeps applied details, recovers from invalid limits and exposes the price", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/catalog");
  const filters = page.getByRole("form", { name: "Поиск жилья" });
  const first = page.getByRole("article").first();
  await expect(first).toBeInViewport();
  await fits(page);
  await filters.getByText("Ещё фильтры").click();
  await filters.getByLabel("Цена от, BYN").fill("2000");
  await filters.getByLabel("Цена до, BYN").fill("1500");
  await filters.getByRole("button", { name: "Найти жильё" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Проверьте параметры");
  await expect(filters.getByLabel("Цена от, BYN")).toHaveValue("2000");
  await filters.getByLabel("Цена от, BYN").fill("100");
  await filters.getByLabel("Сделка").selectOption("rent");
  await filters.getByLabel("Сортировка").selectOption("price_asc");
  await filters.getByRole("button", { name: "Найти жильё" }).click();
  await expect(page).toHaveURL(/sort=price_asc/);
  await expect(filters.getByText("Ещё фильтры (1)")).toBeVisible();
  await expect(first).toContainText("Аренда");
  await first.getByRole("link").first().click();
  await expect(page).toHaveURL(/properties\//);
  await expect(page.getByText(/BYN\/мес\./).first()).toBeInViewport();
  await expect(page.getByRole("group", { name: "Фотографии объекта" })).toBeVisible();
  await fits(page);
  await page.getByRole("link", { name: "В каталог" }).click();
  await filters.getByLabel("Цена до, BYN").fill("1");
  await filters.getByRole("button", { name: "Найти жильё" }).click();
  await expect(page.getByText("Нет объявлений по вашему запросу")).toBeVisible();
  await page.getByRole("link", { name: "Показать все объекты" }).click();
  await expect(first).toBeVisible();
});
