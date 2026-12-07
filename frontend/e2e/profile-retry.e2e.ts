import { createHash } from "node:crypto";

import { expect, test, type BrowserContext } from "@playwright/test";

const auth = "/api/v1/auth";

function fixtureToken(purpose: string, index: number) {
  return createHash("sha256").update(`identity-e2e-${purpose}-${index}`).digest("base64url");
}

async function useReservedSession(context: BrowserContext, origin: string, index: number) {
  await context.addCookies([{
    name: "rea_session", value: fixtureToken("session", index), url: origin,
    httpOnly: true, sameSite: "Lax",
  }]);
}

test("the originating browser can finish the reserved password change after reloading", async ({
  page, context, baseURL,
}) => {
  await useReservedSession(context, baseURL!, 3);
  await page.goto("/account/profile");
  await expect(page).toHaveURL(/\/login$/);
  const pending = page.getByRole("region", { name: "Незавершённое изменение аккаунта" });
  await expect(pending).toBeVisible();
  await page.reload();
  await expect(pending).toBeVisible();
  expect((await page.request.get(auth + "/me")).status()).toBe(401);
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain("csrf");
  await expect(pending.getByLabel("Текущий пароль")).toHaveValue("");
  await pending.getByLabel("Текущий пароль").fill("synthetic rooftop snowcap");
  await pending.getByLabel("Новый пароль").fill("synthetic meadow beyond the ridge");
  await pending.getByRole("button", { name: "Изменить пароль" }).click();
  await expect(page.getByRole("status")).toContainText("Пароль изменён");
  expect((await page.request.get(auth + "/me")).status()).toBe(401);
});

test("after a reload the originating browser can reopen the Email link and finish", async ({
  page, context, baseURL,
}) => {
  await useReservedSession(context, baseURL!, 4);
  const token = fixtureToken("email", 4);
  const link = `/confirm-email#${token}`;
  await page.goto(link);
  const confirm = page.getByRole("button", { name: "Подтвердить новый Email" });
  await expect(confirm).toBeEnabled();
  await expect(page).toHaveURL(/\/confirm-email$/);
  await page.reload();
  await expect(confirm).toBeDisabled();
  await expect(page.getByRole("main").getByRole("alert"))
    .toContainText("Снова откройте ссылку из письма");
  expect(await page.evaluate(() => JSON.stringify({ ...sessionStorage, ...localStorage })))
    .not.toContain(token);
  expect((await page.request.get(auth + "/me")).status()).toBe(401);
  await page.goto(link);
  await expect(confirm).toBeEnabled();
  await confirm.click();
  await expect(page.getByRole("status")).toContainText("Email подтверждён");
});

test("logout revokes the reserved session after a stale guest bootstrap response", async ({
  page, context, request, baseURL,
}) => {
  const origin = new URL(baseURL!).origin;
  await useReservedSession(context, origin, 5);
  await page.goto("/account/profile");
  const pending = page.getByRole("region", { name: "Незавершённое изменение аккаунта" });
  await expect(pending).toBeVisible();
  const guest = await request.post(auth + "/bootstrap", { data: {}, headers: { Origin: origin } });
  expect(guest.status()).toBe(200);
  const guestContext = await guest.json();
  expect(guestContext.kind).toBe("guest");
  await page.route(`**${auth}/bootstrap`, (route) => route.fulfill({ json: guestContext }), { times: 1 });
  const loggedOut = page.waitForResponse((response) =>
    new URL(response.url()).pathname === auth + "/logout" && response.status() === 204,
  );
  await pending.getByRole("button", { name: "Выйти" }).click();
  await loggedOut;
  await expect(pending).toHaveCount(0);
  expect((await context.cookies()).some(({ name }) => name === "rea_session")).toBe(false);
  const replay = await request.post("/api/v1/account/change-password", {
    headers: {
      Origin: origin,
      Cookie: `rea_session=${fixtureToken("session", 5)}`,
      "X-CSRF-Token": fixtureToken("csrf", 5),
    },
    data: {
      current_password: "synthetic rooftop snowcap",
      new_password: "synthetic meadow beyond the ridge",
    },
  });
  expect(replay.status()).toBe(401);
});
