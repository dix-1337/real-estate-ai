import { expect, test, type Page } from "@playwright/test";

async function login(page: Page, email: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Пароль").fill("synthetic rooftop snowcap");
  await page.getByRole("button", { name: "Войти" }).click();
  await page.waitForURL("**/profile");
}

test("catalog, favorites, viewing, administrator inbox and cancellation", async ({ page, browser }) => {
  await login(page, "identity-e2e-6@example.com");
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Найдите свой дом в Минске" })).toBeVisible();
  await page.getByLabel("Сделка").selectOption("rent");
  await page.getByLabel("Район").selectOption("Центральный");
  await page.getByLabel("Цена до, BYN").fill("1450");
  await page.getByRole("button", { name: "Найти жильё" }).click();
  await expect(page).toHaveURL(/catalog\?.*price_max=1450/);
  const card = page.getByRole("article").first();
  await expect(card).toContainText("Центральный");
  await expect(card).toContainText("Аренда");
  await expect.poll(() => card.locator("img").evaluate((image: HTMLImageElement) => image.naturalWidth))
    .toBeGreaterThan(0);
  await card.getByRole("link").first().click();
  await expect(page).toHaveURL(/properties\//);
  await page.getByRole("button", { name: "Фото 2" }).click();
  await expect(page.getByRole("button", { name: "Фото 2" })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "В избранное" }).click();
  await expect(page.getByRole("button", { name: "Убрать из избранного" })).toBeVisible();
  const note = "E2E " + crypto.randomUUID();
  await page.getByLabel("Имя", { exact: true }).fill("Арина");
  await page.getByLabel("Пожелания").fill(note);
  await page.getByRole("button", { name: "Оставить заявку" }).click();
  await expect(page.getByRole("status")).toContainText("Заявка принята");
  await page.getByRole("link", { name: "Избранное" }).click();
  await expect(page.getByRole("article")).toHaveCount(1);
  await page.getByRole("button", { name: "Убрать из избранного" }).click();
  await expect(page.getByText("Вы пока ничего не сохранили")).toBeVisible();

  const admin = await browser.newPage();
  try {
    await login(admin, "admin-e2e@example.com");
    await admin.getByRole("link", { name: "Заявки", exact: true }).click();
    const row = admin.getByRole("article").filter({ hasText: note });
    await expect(row).toContainText("Арина");
    await row.getByRole("button", { name: "Взять в работу" }).click();
    await expect(row).toContainText("В работе");
    await page.getByRole("link", { name: "Заявки", exact: true }).click();
    const mine = page.getByRole("article").filter({ hasText: note });
    await expect(mine).toContainText("В работе");
    await mine.getByRole("button", { name: "Отменить заявку" }).click();
    await expect(mine).toContainText("Отменена");
  } finally {
    await admin.close();
  }
});

test("admin creates, publishes and withdraws a listing", async ({ page }) => {
  await login(page, "admin-e2e@example.com");
  await page.getByRole("link", { name: "Управление" }).click();
  await page.getByRole("button", { name: "Добавить объект" }).click();
  const editor = page.getByRole("dialog");
  const title = "Квартира для просмотра " + crypto.randomUUID().slice(0, 8);
  await editor.getByLabel("Название").fill(title);
  await editor.getByLabel("Адрес").fill("ул. Учебная, 1");
  await editor.getByLabel("Цена").fill("12345");
  await editor.getByLabel("Комнаты").fill("3");
  await editor.getByLabel("Площадь").fill("72.5");
  await editor.getByLabel("Описание").fill("Вымышленный объект для проверки публикации.");
  await editor.getByRole("button", { name: "Создать черновик" }).click();
  const row = page.getByRole("article").filter({ hasText: title });
  await expect(row).toContainText("Черновик");
  await row.getByRole("button", { name: "Опубликовать" }).click();
  await expect(row).toContainText("Опубликован");
  const listings = await page.request.get("/api/v1/properties?price_min=12345&price_max=12345");
  const item = (await listings.json()).items.find((x: { title: string }) => x.title === title);
  expect(item).toBeTruthy();
  await row.getByRole("button", { name: "Снять с публикации" }).click();
  await expect(row).toContainText("Снят с публикации");
  expect((await page.request.get("/api/v1/properties/" + item.id)).status()).toBe(404);
});

test("a guest can request a viewing with an email accepted by the API", async ({ page }) => {
  await page.goto("/catalog?deal=sale");
  await page.getByRole("article").first().getByRole("link").first().click();
  await page.getByLabel("Имя", { exact: true }).fill("Арина");
  await page.getByLabel("Email", { exact: true }).fill("qa!check@example.com");
  const submitted = page.waitForResponse("**/api/v1/requests/viewings");
  await page.getByRole("button", { name: "Оставить заявку" }).click();
  const response = await submitted;
  expect(response.status()).toBe(201);
  expect(await response.json()).toMatchObject({ email: "qa!check@example.com", status: "new" });
  await expect(page.getByRole("status")).toContainText("Заявка принята");
});
