import { expect, test, type BrowserContext } from "@playwright/test";

const authPath = "/api/v1/auth";
const accountA = "identity-e2e-1@example.com";
const accountB = "identity-e2e-2@example.com";
const password = "synthetic rooftop snowcap";

async function signIn(context: BrowserContext, origin: string, email: string) {
  const guest = await context.request.post(authPath + "/bootstrap", {
    data: {},
    headers: { Origin: origin },
  });
  expect(guest.status()).toBe(200);
  const guestBody = await guest.json();
  const oldGuest = (await context.cookies()).find((cookie) => cookie.name === "rea_guest")!;
  const session = await context.request.post(authPath + "/login", {
    data: { email, password },
    headers: { Origin: origin, "X-CSRF-Token": guestBody.csrf_token },
  });
  expect(session.status()).toBe(200);
  const headers = session.headersArray().filter((item) => item.name.toLowerCase() === "set-cookie");
  expect(headers).toHaveLength(2);
  expect(headers.some((item) => /rea_session=.*HttpOnly.*SameSite=lax/i.test(item.value))).toBe(true);
  expect(headers.some((item) => /rea_guest=.*Max-Age=0/.test(item.value))).toBe(true);
  expect((await session.json()).csrf_token).not.toBe(guestBody.csrf_token);
  const cookie = (await context.cookies()).find((cookie) => cookie.name === "rea_session")!;
  expect(cookie.value).not.toBe(oldGuest.value);
  expect(cookie).toMatchObject({ httpOnly: true, sameSite: "Lax", secure: false, path: "/" });
  return { cookie, oldGuest, oldCsrf: guestBody.csrf_token };
}

test("login and logout use the same-origin browser flow", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Войти" }).click();
  await page.getByLabel("Email").fill(accountA);
  await page.getByLabel("Пароль").fill(password);
  await page.getByRole("button", { name: "Войти" }).click();
  await page.waitForURL("**/account/profile");
  await expect(page.getByText(accountA)).toBeVisible();
  expect(await page.evaluate(() => document.cookie)).not.toContain("rea_session");
  await page.getByRole("button", { name: "Выйти" }).click();
  await page.waitForURL("**/login");
  await page.goto("/account/profile");
  await page.waitForURL("**/login");
  await expect(page.getByText(accountA)).toHaveCount(0);
});

test("SPK-07 isolates SSR and rejects old guest and revoked account tokens", async ({
  browser,
  baseURL,
}) => {
  const origin = new URL(baseURL!).origin;
  const a = await browser.newContext({ baseURL, javaScriptEnabled: false });
  const b = await browser.newContext({ baseURL, javaScriptEnabled: false });
  try {
    const bootstrap = await a.request.post(authPath + "/bootstrap", { data: {} });
    expect(bootstrap.status()).toBe(403);
    const signedA = await signIn(a, origin, accountA);
    const signedB = await signIn(b, origin, accountB);
    expect(signedA.cookie.value).not.toBe(signedB.cookie.value);
    const pageA = await a.newPage();
    const pageB = await b.newPage();
    const [responseA, responseB] = await Promise.all([
      pageA.goto("/account/profile"),
      pageB.goto("/account/profile"),
    ]);
    for (const response of [responseA, responseB]) {
      expect(response!.headers()["cache-control"]).toContain("no-store");
      if (process.env.REA_E2E_NEXT_DEV !== "1") {
        expect(response!.headers()["cache-control"]).toContain("private");
      }
    }
    await expect(pageA.getByText(accountA)).toBeVisible();
    await expect(pageA.getByText(accountB)).toHaveCount(0);
    await expect(pageB.getByText(accountB)).toBeVisible();
    await expect(pageB.getByText(accountA)).toHaveCount(0);
    await pageB.reload();
    await expect(pageB.getByText(accountB)).toBeVisible();

    const rejected = await a.request.post(authPath + "/logout", {
      data: {}, headers: { Origin: origin, "X-CSRF-Token": signedA.oldCsrf },
    });
    expect(rejected.status()).toBe(403);
    const replayGuest = await a.request.post(authPath + "/login", {
      data: { email: accountA, password },
      headers: {
        Origin: origin, "X-CSRF-Token": signedA.oldCsrf,
        Cookie: "rea_guest=" + signedA.oldGuest.value,
      },
    });
    expect(replayGuest.status()).toBe(403);
    const contextA = await a.request.post(authPath + "/bootstrap", {
      data: {}, headers: { Origin: origin },
    });
    const csrf = (await contextA.json()).csrf_token;
    expect((await a.request.post(authPath + "/logout", {
      data: {}, headers: { Origin: origin, "X-CSRF-Token": csrf },
    })).status()).toBe(204);
    const replay = await a.request.get(authPath + "/me", {
      headers: { Cookie: "rea_session=" + signedA.cookie.value },
    });
    expect(replay.status()).toBe(401);
    expect((await b.request.get(authPath + "/me")).status()).toBe(200);
  } finally {
    await Promise.all([a.close(), b.close()]);
  }
});
