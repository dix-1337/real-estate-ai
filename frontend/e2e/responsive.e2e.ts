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

test("unavailable gallery thumbnails fit their frames on narrow screens", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("**/properties/*/photos/*", route => route.fulfill({ status: 503 }));
  await page.goto("/catalog");
  await page.getByRole("article").first().getByRole("link").first().click();
  const gallery = page.getByRole("group", { name: "Фотографии объекта" });
  await expect(gallery.locator(".gallery-main")).toContainText("Фото недоступно");
  const thumb = gallery.getByRole("button", { name: "Фото 1", exact: true });
  await expect(thumb.locator(".photo-missing")).toBeVisible();
  expect(await thumb.evaluate(el =>
    el.scrollHeight <= el.clientHeight && el.scrollWidth <= el.clientWidth)).toBe(true);
  await fits(page);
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
  await expect(filters.getByLabel("Сделка")).toHaveValue("rent");
  await expect(filters.getByLabel("Сортировка")).toHaveValue("price_asc");
  await expect(filters.getByLabel("Цена до, BYN")).toHaveValue("1500");
  await filters.getByText("Ещё фильтры").click();
  await expect(filters.getByLabel("Цена от, BYN")).toHaveValue("100");
  await filters.getByLabel("Цена от, BYN").clear();
  await filters.getByLabel("Цена до, BYN").fill("1");
  await filters.getByRole("button", { name: "Найти жильё" }).click();
  await expect(page.getByText("Нет объявлений по вашему запросу")).toBeVisible();
  await page.getByRole("link", { name: "Показать все объекты" }).click();
  await expect(first).toBeVisible();
});

test("the listing links back to the same catalog page with only search parameters", async ({ page }) => {
  const search = "/catalog?deal=sale&sort=price_asc&page=2";
  await page.goto(search + "&return=https%3A%2F%2Fexample.com");
  const first = page.getByRole("article").first().getByRole("link").first();
  const selected = await first.getAttribute("href");
  expect(selected).not.toContain("return");
  await first.click();
  await page.waitForURL("**/properties/*");
  const listing = new URL(page.url());
  listing.searchParams.set("return", "https://example.com");
  await page.goto(listing.href);
  const back = page.getByRole("link", { name: "В каталог" });
  await expect(back).toHaveAttribute("href", search);
  await back.click();
  await expect(page).toHaveURL(search);
  await expect(first).toHaveAttribute("href", selected!);
});

test("an outdated catalog page returns to the last matching page without losing filters", async ({ page }) => {
  const result = await page.request.get("/api/v1/properties?deal=sale&sort=price_asc");
  expect(result.ok()).toBe(true);
  const { total, size } = await result.json();
  const last = Math.ceil(total / size);
  expect(last).toBeGreaterThan(1);
  await page.goto("/catalog?deal=sale&sort=price_asc&page=999");
  await expect(page).toHaveURL("/catalog?deal=sale&sort=price_asc&page=" + last);
  await expect(page.getByRole("navigation", { name: "Страницы" })).toContainText(last + " из " + last);
  await expect(page.getByRole("article").first()).toBeVisible();
  await expect(page.getByText("Нет объявлений по вашему запросу")).toHaveCount(0);
});
