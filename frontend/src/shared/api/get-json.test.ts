import { afterEach, expect, test, vi } from "vitest";

import { getJson } from "./get-json";

const readyPath = "/api/v1/health/ready";

afterEach(() => vi.unstubAllGlobals());

test("requests uncached JSON from the browser origin", async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json({ status: "ready" }));
  vi.stubGlobal("fetch", fetch);

  await expect(getJson(readyPath)).resolves.toEqual({ status: "ready" });
  expect(fetch).toHaveBeenCalledWith(
    readyPath,
    expect.objectContaining({ cache: "no-store", credentials: "same-origin", redirect: "error" }),
  );
});

test("preserves the machine code and trace ID from a problem response", async () => {
  vi.stubGlobal("fetch", async () =>
    Response.json(
      { status: 503, code: "SERVICE_UNAVAILABLE", trace_id: "trace", detail: "private details" },
      { status: 503, headers: { "Content-Type": "application/problem+json; charset=utf-8" } },
    ),
  );

  await expect(getJson(readyPath)).rejects.toMatchObject({
    message: "API request failed",
    failure: { kind: "problem", status: 503, code: "SERVICE_UNAVAILABLE", traceId: "trace" },
  });
});

test.each([
  [new Response("<html>", { status: 502 }), "http", 502],
  [new Response("{", { status: 503, headers: { "Content-Type": "application/problem+json" } }), "http", 503],
  [new Response("{", { headers: { "Content-Type": "application/json" } }), "invalid-response", 200],
] as const)("classifies an unexpected response", async (response, kind, status) => {
  vi.stubGlobal("fetch", async () => response);

  await expect(getJson(readyPath)).rejects.toMatchObject({ failure: { kind, status } });
});

test("classifies a failed connection without exposing the request URL", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("internal address")));

  await expect(getJson(readyPath, "http://backend:8000")).rejects.toMatchObject({
    message: "API request failed",
    failure: { kind: "network" },
  });
});
