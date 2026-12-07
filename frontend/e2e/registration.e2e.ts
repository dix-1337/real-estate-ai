import { randomUUID } from "node:crypto";

import { expect, test } from "@playwright/test";

const mailpit = process.env.REA_E2E_MAILPIT_ORIGIN || "http://127.0.0.1:8025";

test("a Client can register, confirm through Mailpit, and sign in", async ({ page, request }) => {
  const email = `client-${randomUUID()}@example.com`;
  const password = "Synthetic violet password";
  await page.goto("/login");
  await page.getByRole("link", { name: "Зарегистрироваться" }).click();
  await expect(page.getByRole("heading", { name: "Регистрация" })).toBeVisible();
  await page.getByRole("textbox", { name: "Email", exact: true }).fill(email);
  await page.getByLabel("Пароль", { exact: true }).fill(password);
  await page.getByRole("checkbox").check();
  await expect(page.getByRole("textbox", { name: "Email", exact: true })).toHaveValue(email);
  await page.getByRole("button", { name: "Зарегистрироваться" }).click();
  await expect(page.getByRole("status")).toContainText("Запрос принят");

  let messageId: string | undefined;
  await expect.poll(async () => {
    const response = await request.get(`${mailpit}/api/v1/messages`);
    if (!response.ok()) return false;
    const { messages } = await response.json() as {
      messages: Array<{ ID: string; To: Array<{ Address: string }> }>;
    };
    messageId = messages.find((message) => message.To.some(({ Address }) => Address === email))?.ID;
    return Boolean(messageId);
  }, { timeout: 20_000 }).toBe(true);
  const message = await request.get(`${mailpit}/api/v1/message/${messageId}`);
  expect(message.ok()).toBe(true);
  const { Text } = await message.json() as { Text: string };
  const link = Text.match(/https?:\/\/[^\s]+\/verify-email#[A-Za-z0-9_-]{43}/)?.[0];
  expect(Boolean(link)).toBe(true);
  const target = new URL(link!);
  expect(target.origin).toBe(new URL(page.url()).origin);
  expect(Text.includes(password)).toBe(false);

  await page.goto("/login");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Пароль", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Войти", exact: true }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Подтвердите Email" })).toBeVisible();
  expect((await page.request.get("/api/v1/auth/me")).status()).toBe(401);

  const get = await page.request.get(target.pathname);
  expect(get.headers()["referrer-policy"]).toBe("no-referrer");
  expect((await page.request.get("/api/v1/auth/me")).status()).toBe(401);
  await page.evaluate((url) => { window.location.assign(url); }, target.href);
  await expect(page.getByRole("button", { name: "Подтвердить Email" })).toBeEnabled();
  await page.waitForFunction(() => location.pathname === "/verify-email" && !location.hash);
  await page.getByLabel("Пароль, заданный при регистрации").fill(password);
  await page.getByRole("button", { name: "Подтвердить Email" }).click();
  await expect(page.getByRole("status")).toHaveText("Email подтверждён.");
  expect((await page.request.get("/api/v1/auth/me")).status()).toBe(401);

  await page.getByRole("link", { name: "Войти" }).click();
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Пароль", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Войти", exact: true }).click();
  await expect(page).toHaveURL(/\/account\/profile$/);
  await expect(page.getByText(email)).toBeVisible();
});
