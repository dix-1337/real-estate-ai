import { randomUUID } from "node:crypto";

import { expect, test, type APIRequestContext } from "@playwright/test";

const mailpit = process.env.REA_E2E_MAILPIT_ORIGIN || "http://127.0.0.1:8025";

async function mailLink(request: APIRequestContext, email: string, route: string) {
  let link: string | undefined;
  let text: string | undefined;
  const pattern = new RegExp(`https?://[^\\s]+/${route}#[A-Za-z0-9_-]{43}`);
  await expect.poll(async () => {
    const response = await request.get(`${mailpit}/api/v1/messages`);
    if (!response.ok()) return false;
    const { messages } = await response.json() as {
      messages: Array<{ ID: string; To: Array<{ Address: string }> }>;
    };
    for (const message of messages.filter((item) => item.To.some(({ Address }) => Address === email))) {
      const delivery = await request.get(`${mailpit}/api/v1/message/${message.ID}`);
      if (!delivery.ok()) continue;
      const { Text } = await delivery.json() as { Text: string };
      link = Text.match(pattern)?.[0];
      if (link) {
        text = Text;
        return true;
      }
    }
    return false;
  }, { timeout: 20_000 }).toBe(true);
  return { target: new URL(link!), text: text! };
}

const auth = "/api/v1/auth";

async function guestHeaders(request: APIRequestContext, origin: string) {
  const session = await request.post(auth + "/bootstrap", { data: {}, headers: { Origin: origin } });
  expect(session.status()).toBe(200);
  const guest = await session.json();
  expect(guest.kind).toBe("guest");
  return { Origin: origin, "X-CSRF-Token": guest.csrf_token as string };
}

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

  const { target, text } = await mailLink(request, email, "verify-email");
  expect(target.origin).toBe(new URL(page.url()).origin);
  expect(text.includes(password)).toBe(false);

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

test("Mailpit recovery changes the password and revokes the existing session", async ({
  page, request, baseURL,
}) => {
  const origin = new URL(baseURL!).origin;
  const email = `recovery-${randomUUID()}@example.com`;
  const oldPassword = "Synthetic violet meadow";
  const newPassword = "Synthetic oak beside a river";
  const registrationHeaders = await guestHeaders(request, origin);
  const registered = await request.post(auth + "/register", {
    data: {
      email, password: oldPassword, consent_version: "local-demo-v1", consent_accepted: true,
    },
    headers: registrationHeaders,
  });
  expect(registered.status()).toBe(202);
  const verification = await mailLink(request, email, "verify-email");
  const verified = await request.post(auth + "/verify-email", {
    data: { token: verification.target.hash.slice(1), password: oldPassword },
    headers: registrationHeaders,
  });
  expect(verified.status()).toBe(204);
  const session = await request.post(auth + "/login", {
    data: { email, password: oldPassword }, headers: registrationHeaders,
  });
  expect(session.status()).toBe(200);

  await page.goto("/login");
  await page.getByRole("link", { name: "Забыли пароль?" }).click();
  await expect(page.getByRole("heading", { name: "Восстановление пароля" })).toBeVisible();
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByRole("button", { name: "Запросить ссылку" }).click();
  await expect(page.getByRole("status")).toHaveText(
    "Если для этого адреса доступно восстановление, письмо придёт на почту.",
  );

  const { target, text } = await mailLink(request, email, "reset-password");
  expect(target.origin).toBe(origin);
  expect(text.includes(oldPassword)).toBe(false);
  const get = await page.request.get(target.pathname);
  expect(get.headers()["referrer-policy"]).toBe("no-referrer");
  expect(get.headers()["x-robots-tag"]).toBe("noindex");
  expect(get.headers()["cache-control"]).toContain("no-store");
  await page.evaluate((url) => { window.location.assign(url); }, target.href);
  await expect(page.getByRole("button", { name: "Изменить пароль" })).toBeEnabled();
  await expect(page).toHaveURL(`${origin}/reset-password`);
  expect((await request.get(auth + "/me")).status()).toBe(200);

  await page.getByLabel("Новый пароль", { exact: true }).fill(newPassword);
  await page.getByRole("button", { name: "Изменить пароль" }).click();
  await expect(page.getByRole("status")).toHaveText("Пароль изменён. Войдите с новым паролем.");
  expect((await request.get(auth + "/me")).status()).toBe(401);
  expect((await page.request.get(auth + "/me")).status()).toBe(401);

  await page.getByRole("link", { name: "Войти" }).click();
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Пароль", { exact: true }).fill(oldPassword);
  await page.getByRole("button", { name: "Войти", exact: true }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Неверный Email или пароль." })).toBeVisible();
  await page.getByLabel("Пароль", { exact: true }).fill(newPassword);
  await page.getByRole("button", { name: "Войти", exact: true }).click();
  await expect(page).toHaveURL(/\/account\/profile$/);
});
