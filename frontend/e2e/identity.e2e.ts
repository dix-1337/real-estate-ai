import { expect, test, type BrowserContext } from "@playwright/test";

const authPath = "/api/v1/auth";
const accountA = "identity-e2e-1@example.com";
const accountB = "identity-e2e-2@example.com";
const password = "synthetic rooftop snowcap";

test("skipping navigation preserves the email token on confirmation and recovery pages", async ({ page }) => {
  for (const [path, action] of [
    ["/verify-email", "Подтвердить Email"],
    ["/reset-password", "Изменить пароль"],
    ["/confirm-email", "Подтвердить новый Email"],
  ]) {
    await page.goto(path + "#" + "A".repeat(43));
    const submit = page.getByRole("button", { name: action });
    await expect(submit).toBeEnabled();
    await expect(page).toHaveURL(path);
    await page.keyboard.press("Tab");
    await expect(page.getByRole("link", { name: "Перейти к содержанию" })).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page.getByRole("main")).toBeFocused();
    await expect(page).toHaveURL(path + "#main-content");
    await expect(submit).toBeEnabled();
    await page.evaluate(() => { location.hash = "invalid"; });
    await expect(submit).toBeDisabled();
    await expect(page).toHaveURL(path);
  }
});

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

for (const mode of ["disabled", "blocked"] as const) {
  test(`native sign-in submission keeps credentials out of requests with scripts ${mode}`, async ({ browser, baseURL }) => {
    const context = await browser.newContext({ baseURL, javaScriptEnabled: mode !== "disabled" });
    try {
      const page = await context.newPage();
      if (mode === "blocked") await page.route("**/_next/**", (route) => route.abort());
      await page.goto("/login");
      const [submission] = await Promise.all([
        page.waitForRequest((request) => new URL(request.url()).pathname === "/login"),
        page.locator("form").evaluate((form: HTMLFormElement, values) => {
          form.querySelector<HTMLInputElement>('input[autocomplete="username"]')!.value = values.email;
          form.querySelector<HTMLInputElement>('input[type="password"]')!.value = values.password;
          form.submit();
        }, { email: accountA, password }),
      ]);
      expect(new URL(submission.url()).search).toBe("");
      expect(submission.method()).toBe("POST");
      expect(submission.postData() ?? "").not.toMatch(/password|email/);
    } finally {
      await context.close();
    }
  });
}

test("a bootstrap response delivered after login cannot discard the new auth cookie", async ({
  page, context, request, baseURL,
}) => {
  const origin = new URL(baseURL!).origin;
  // A stale local cookie with an ID that PostgreSQL has never issued.
  await context.addCookies([{ name: "rea_session", value: "A".repeat(43), url: origin }]);
  await page.goto("/");
  const bootstrapSent = Promise.withResolvers<void>();
  const releaseBootstrap = Promise.withResolvers<void>();
  await page.route(authPath + "/bootstrap", async (route) => {
    try {
      const response = await request.post(route.request().url(), {
        data: {},
        headers: await route.request().allHeaders(),
      });
      expect(response.status()).toBe(200);
      expect((await response.json()).kind).toBe("guest");
      bootstrapSent.resolve();
      await releaseBootstrap.promise;
      await route.fulfill({ response });
    } catch (error) {
      bootstrapSent.reject(error);
      throw error;
    }
  }, { times: 1 });
  const slow = page.evaluate(async (path) => {
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    });
    return { status: response.status, csrf: (await response.json()).csrf_token };
  }, authPath + "/bootstrap");

  try {
    await bootstrapSent.promise;
    const { cookie } = await signIn(context, origin, accountA);
    expect((await context.request.get(authPath + "/me")).status()).toBe(200);
    releaseBootstrap.resolve();
    const lateGuest = await slow;
    expect(lateGuest.status).toBe(200);
    const retained = (await context.cookies()).find((current) => current.name === "rea_session");
    expect(retained?.value === cookie.value).toBe(true);
    const me = await context.request.get(authPath + "/me");
    expect(me.status()).toBe(200);
    expect((await me.json()).email).toBe(accountA);
    const wrongContext = await context.request.post(authPath + "/login", {
      data: { email: accountA, password },
      headers: { Origin: origin, "X-CSRF-Token": lateGuest.csrf },
    });
    expect(wrongContext.status()).toBe(403);
  } finally {
    releaseBootstrap.resolve();
    await slow.catch(() => undefined);
  }
});
