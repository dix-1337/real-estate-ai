import { expect, test, type Page } from "@playwright/test";

const first = "Снять квартиру в Минске до 1800 BYN";
const dialog = (page: Page) => page.getByRole("log");
const input = (page: Page) => page.getByRole("textbox", { name: "Сообщение" });

async function demoMode(page: Page) {
  const config = await page.request.get("/api/v1/assistant/config");
  expect(await config.json()).toEqual({ mode: "demo", available: true });
}

async function ask(page: Page, question: string) {
  await input(page).fill(question);
  const response = page.waitForResponse(r => r.url().endsWith("/assistant/messages"));
  await input(page).press("Enter");
  const stream = await response;
  expect(stream.status()).toBe(200);
  expect(stream.headers()["content-type"]).toContain("text/event-stream");
  expect(stream.headers()["cache-control"]).toContain("no-store");
  await expect(input(page)).toBeEnabled({ timeout: 15_000 });
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
}

test("client continues a search after reload and deletes private history", async ({ page }) => {
  await demoMode(page);
  await page.goto("/login");
  await page.getByLabel("Email").fill("identity-e2e-6@example.com");
  await page.getByLabel("Пароль").fill("synthetic rooftop snowcap");
  await page.getByRole("button", { name: "Войти" }).click();
  await page.waitForURL("**/account/profile");
  await page.getByRole("link", { name: "AI-консультант" }).click();
  await expect(page.getByText("Демо · без внешней LLM")).toBeVisible();
  const search = first + " · " + crypto.randomUUID().slice(0, 8);
  await ask(page, search);
  const cards = dialog(page).getByRole("article");
  await expect(cards).toHaveCount(5);
  const url = await cards.first().getByRole("link").first().getAttribute("href");
  const record = await page.request.get("/api/v1" + url);
  expect(record.ok()).toBeTruthy();
  const listing = await record.json();
  expect(listing.price).toBeLessThanOrEqual(1800);
  expect(listing.deal).toBe("rent");
  await page.reload();
  const entry = page.getByRole("complementary", { name: "Диалоги" }).getByRole("button", { name: search });
  await entry.click();
  await expect(cards).toHaveCount(5);
  await ask(page, "Подробнее о первом");
  await expect(dialog(page)).toContainText(listing.title);
  await expect(cards.last().getByRole("link").first()).toHaveAttribute("href", url!);
  await ask(page, "Расскажи о Первомайском районе");
  await expect(dialog(page)).toContainText("парк Челюскинцев");
  await expect(cards).toHaveCount(6);
  await ask(page, "Как записаться на просмотр?");
  await expect(dialog(page)).toContainText("Сама заявка не бронирует жильё");
  await dialog(page).getByText(/Источник · Как записаться/).click();
  await expect(dialog(page).getByText("Регламент демо-агентства", { exact: false })).toBeVisible();
  page.once("dialog", async confirm => { await confirm.accept(); });
  await page.getByRole("button", { name: "Удалить диалог" }).click();
  await expect(dialog(page).getByRole("heading", { name: "Какое жильё вы ищете?" })).toBeVisible();
  await expect(entry).toHaveCount(0);
});

test("mobile guest asks about the current listing, district and missing data", async ({ page }) => {
  await demoMode(page);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/catalog");
  await page.getByRole("article").first().getByRole("link").first().click();
  await page.waitForURL("**/properties/*");
  const url = new URL(page.url()).pathname;
  await page.getByRole("link", { name: "Спросить об объекте" }).click();
  await page.getByRole("button", { name: "Расскажи об этом объекте" }).click();
  await expect(dialog(page).getByRole("article").getByRole("link").first()).toHaveAttribute("href", url);
  await page.getByRole("button", { name: "Новый диалог" }).click();
  await ask(page, "Расскажи о Первомайском районе");
  await expect(dialog(page)).toContainText("парк Челюскинцев");
  await dialog(page).getByText(/Источник · Первомайский/).click();
  await expect(dialog(page).getByRole("link", { name: /Rajon.by/ })).toHaveAttribute(
    "href", /^https:\/\/minsk-pervomajskij\.rajon\.by\//,
  );
  await ask(page, "Какая комиссия агентства?");
  await expect(dialog(page)).toContainText("нет достаточных сведений");
  await expect(dialog(page).locator("details")).toHaveCount(1);
  await ask(page, "Снять квартиру до 1 рубля");
  await expect(dialog(page)).toContainText("активных объявлений нет");
  await expect(dialog(page).getByRole("article")).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test("interrupted stream is recovered with GET without a second POST", async ({ page }) => {
  await demoMode(page);
  let calls = 0;
  await page.route("**/api/v1/assistant/messages", async route => {
    calls++;
    const response = await route.fetch();
    const [frame] = (await response.text()).split("\n\n");
    await route.fulfill({ response, body: frame + "\n\n" });
  });
  await page.goto("/assistant");
  await page.getByRole("button", { name: first }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Поток прервался");
  await page.getByRole("button", { name: "Обновить диалог" }).click();
  await expect(dialog(page).getByRole("article")).toHaveCount(5);
  await expect(input(page)).toHaveValue("");
  await input(page).fill("Ещё один вопрос");
  await page.route("**/api/v1/assistant/conversations/*", route => route.fulfill({ status: 503 }), { times: 1 });
  await page.getByRole("button", { name: "Обновить диалог" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Не удалось открыть");
  await expect(dialog(page).getByRole("article")).toHaveCount(5);
  await expect(input(page)).toHaveValue("Ещё один вопрос");
  await page.getByRole("button", { name: "Обновить диалог" }).click();
  await expect(input(page)).toBeEnabled();
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
  await expect(input(page)).toHaveValue("Ещё один вопрос");
  expect(calls).toBe(1);
});

test("a change from demo to real blocks sending the question", async ({ page }) => {
  await demoMode(page);
  await page.goto("/assistant");
  let sent = false;
  await page.route("**/api/v1/assistant/config", route => route.fulfill({ json: { mode: "real", available: true } }));
  await page.route("**/api/v1/assistant/messages", route => {
    sent = true;
    return route.abort();
  });
  await page.getByRole("button", { name: first }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Режим консультанта изменился");
  await expect(input(page)).toHaveValue(first);
  expect(sent).toBe(false);
});

test("phone shows one complete recommendation at a time and keeps the composer visible", async ({ page }) => {
  await demoMode(page);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/assistant");
  await ask(page, first);
  const cards = dialog(page).getByRole("article");
  await expect(cards).toHaveCount(5);
  const previous = dialog(page).getByRole("button", { name: "Предыдущий вариант" });
  const next = dialog(page).getByRole("button", { name: "Следующий вариант" });
  await expect(previous).toBeDisabled();
  await next.click();
  await expect(cards.nth(1)).toBeInViewport({ ratio: 0.95 });
  await expect(previous).toBeEnabled();
  await previous.click();
  await expect(cards.first()).toBeInViewport({ ratio: 0.95 });
  await expect(input(page)).toBeInViewport({ ratio: 1 });
  expect(await page.evaluate(() => document.documentElement.scrollHeight)).toBeLessThanOrEqual(844);
});
