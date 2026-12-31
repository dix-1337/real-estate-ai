import type { paths } from "./schema";

type JsonResponses = {
  [Path in keyof paths]: paths[Path]["get"] extends {
    responses: { 200: { content: { "application/json": infer Data } } };
  }
    ? Data
    : never;
};

export type JsonGetPath = {
  [Path in keyof JsonResponses]: JsonResponses[Path] extends never ? never : Path;
}[keyof JsonResponses];

type ApiFailure =
  | { kind: "network" }
  | { kind: "http" | "invalid-response"; status: number }
  | { kind: "problem"; status: number; code: string; traceId: string };

export class ApiError extends Error {
  constructor(readonly failure: ApiFailure) {
    super("API request failed");
    this.name = "ApiError";
  }
}

function mediaType(response: Response) {
  return response.headers.get("content-type")?.split(";", 1)[0].trim().toLowerCase();
}

export async function getJson<Path extends JsonGetPath>(
  path: Path,
  origin = "",
  cookie?: string,
  options?: { params?: Record<string, string>; query?: URLSearchParams },
): Promise<JsonResponses[Path]> {
  let response: Response;
  try {
    const resource = path.replace(/\{(\w+)\}/g, (_, key) => {
      const value = options?.params?.[key];
      if (!value || !/^[a-zA-Z0-9_-]+$/.test(value)) throw new Error("Invalid identifier");
      return value;
    });
    const query = options?.query?.toString();
    response = await fetch(origin + resource + (query ? "?" + query : ""), {
      headers: {
        Accept: "application/json, application/problem+json",
        ...(cookie ? { Cookie: cookie } : {}),
      },
      cache: "no-store",
      credentials: "same-origin",
      redirect: "error",
      signal: AbortSignal.timeout(5_000),
    });
  } catch {
    throw new ApiError({ kind: "network" });
  }

  const { status } = response;
  if (!response.ok) {
    if (mediaType(response) === "application/problem+json") {
      const problem: unknown = await response.json().catch(() => undefined);
      if (
        problem &&
        typeof problem === "object" &&
        "status" in problem &&
        problem.status === status &&
        "code" in problem &&
        typeof problem.code === "string" &&
        "trace_id" in problem &&
        typeof problem.trace_id === "string"
      ) {
        throw new ApiError({ kind: "problem", status, code: problem.code, traceId: problem.trace_id });
      }
    }
    throw new ApiError({ kind: "http", status });
  }

  if (status !== 200 || mediaType(response) !== "application/json") {
    throw new ApiError({ kind: "invalid-response", status });
  }

  try {
    return (await response.json()) as JsonResponses[Path];
  } catch {
    throw new ApiError({ kind: "invalid-response", status });
  }
}
