import { expect, test } from "@playwright/test";

const readyPath = "/api/v1/health/ready";

test.describe("server rendering", () => {
  test.use({ javaScriptEnabled: false });

  test("renders API readiness in the initial document", async ({ page }) => {
    expect((await page.goto("/"))?.status()).toBe(200);
    await expect(page.getByRole("status")).toHaveText("Сервис доступен");
  });
});

test("refreshes readiness through the same origin and handles API errors", async ({ page }) => {
  await page.goto("/");
  const button = page.getByRole("button", { name: "Проверить доступность" });
  const status = page.getByRole("status");
  const readyUrl = new URL(readyPath, page.url()).href;

  const responsePromise = page.waitForResponse(readyUrl);
  await button.click();
  const response = await responsePromise;
  expect(response.status()).toBe(200);
  expect(await response.json()).toEqual({ status: "ready" });
  await expect(status).toHaveText("Сервис доступен");

  await page.route(readyUrl, async (route) => {
    await expect(status).toHaveText("Проверяем доступность сервиса…");
    await route.fulfill({
      status: 503,
      contentType: "application/problem+json",
      json: {
        type: "about:blank",
        title: "Service Unavailable",
        status: 503,
        code: "SERVICE_UNAVAILABLE",
        trace_id: "synthetic-trace",
        detail: "synthetic-internal-detail",
      },
    });
  });
  await button.click();
  await expect(status).toHaveText("Сервис временно недоступен. Попробуйте ещё раз.");
  await expect(page.getByText("synthetic-internal-detail")).toHaveCount(0);
  await page.unroute(readyUrl);
  await button.click();
  await expect(status).toHaveText("Сервис доступен");
});

test("preserves a real backend problem and trace header through the rewrite", async ({ page }) => {
  await page.goto("/");
  const failure = await page.evaluate(async () => {
    const response = await fetch("/api/v1/fnd06-missing");
    return {
      status: response.status,
      contentType: response.headers.get("content-type"),
      traceId: response.headers.get("x-trace-id"),
      body: await response.json(),
    };
  });

  expect(failure.status).toBe(404);
  expect(failure.contentType).toBe("application/problem+json");
  expect(failure.traceId).toMatch(/^[a-f0-9]{32}$/);
  expect(failure.body).toMatchObject({
    status: 404,
    code: "RESOURCE_NOT_FOUND",
    trace_id: failure.traceId,
  });
});
