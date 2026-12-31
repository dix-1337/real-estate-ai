import { z } from "zod";

import { demoPhotos, districts } from "@/entities/property/info";
import { getJson } from "@/shared/api/get-json";
import { csrfFor } from "@/shared/api/actions";
import { IdentityRequestError } from "@/shared/api/identity-client";
import type { components } from "@/shared/api/schema";

type Api = components["schemas"];
const id = z.uuid();
const dateTime = z.iso.datetime({ offset: true });
const positive = z.number().int().positive();
const optionalFeature = z.boolean().nullable().optional();
const listing = z.strictObject({
  id, title: z.string(), description: z.string(), address: z.string(),
  deal: z.enum(["rent", "sale"]), kind: z.enum(["apartment", "house", "room"]),
  district: z.enum(districts), price: positive, rooms: positive, area: z.number().positive(),
  floor: positive.nullish(), floors: positive.nullish(),
  furnished: optionalFeature, pets: optionalFeature, balcony: optionalFeature, parking: optionalFeature,
  photos: z.array(positive.max(demoPhotos.last)).min(1).max(demoPhotos.perListing),
});
const source = z.strictObject({
  id, title: z.string(), source: z.string(), body: z.string(), checked_on: z.iso.date(),
  url: z.url({ protocol: /^https$/ }).nullable(),
});
const answer = z.strictObject({
  text: z.string().min(1).max(10000), listings: z.array(listing).max(5), sources: z.array(source).max(4),
});
const fields = {
  request_id: id, question: z.string().min(1).max(800), created_at: dateTime,
  mode: z.enum(["real", "demo"]),
};
const saved = z.strictObject({ ...fields, status: z.literal("completed"), answer });
const turn = z.union([
  saved,
  z.strictObject({ ...fields, status: z.enum(["running", "failed"]), answer: z.null() }),
]);

export const dialogSchema = z.strictObject({
  id, title: z.string(), updated_at: dateTime, has_earlier: z.boolean(), turns: z.array(turn).max(20),
}) satisfies z.ZodType<Api["Dialog"]>;

const schema = z.discriminatedUnion("type", [
  z.strictObject({ type: z.literal("started"), request_id: id, conversation_id: id }),
  z.strictObject({ type: z.literal("status"), request_id: id, message: z.string().max(120) }),
  z.strictObject({ type: z.literal("text_delta"), request_id: id, text: z.string().min(1) }),
  z.strictObject({ type: z.literal("completed"), request_id: id, turn: saved }),
  z.strictObject({ type: z.literal("error"), request_id: id, code: z.string() }),
]);

type StreamEvent = z.infer<typeof schema>;
type Progress = Exclude<StreamEvent, { type: "error" | "completed" }>;

function interrupted(): never {
  throw new IdentityRequestError(0, "AI_STREAM_INTERRUPTED");
}

// The API sends one JSON data line per event. Chunk boundaries can split UTF-8 code points.
export async function readAnswer(
  body: ReadableStream<Uint8Array>, request: Api["Ask"], onProgress: (event: Progress) => void,
): Promise<Api["Turn"]> {
  const reader = body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let buffer = "";
  let started = false;
  let received = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) return interrupted();
      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split(/\r?\n\r?\n/);
      buffer = frames.pop() ?? "";
      if (buffer.length > 100_000) return interrupted();
      for (const frame of frames) {
        if (frame.startsWith(":")) continue;
        if (!frame.startsWith("data: ") || frame.length > 100_000) return interrupted();
        const event = schema.parse(JSON.parse(frame.slice(6)));
        if (event.request_id !== request.request_id) return interrupted();
        if (event.type === "started") {
          if (started || (request.conversation_id && event.conversation_id !== request.conversation_id)) {
            return interrupted();
          }
          started = true;
        } else if (!started) return interrupted();
        if (event.type === "error") throw new IdentityRequestError(0, event.code);
        if (event.type === "completed") {
          if (event.turn.request_id !== request.request_id || event.turn.question !== request.message
            || event.turn.answer.text !== received) return interrupted();
          return event.turn;
        }
        if (event.type === "text_delta") {
          received += event.text;
          if (received.length > 10_000) return interrupted();
        }
        onProgress(event);
      }
    }
  } catch (error) {
    if (error instanceof IdentityRequestError) throw error;
    return interrupted();
  } finally {
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
}

export async function sendQuestion(
  account: string | null, mode: Api["Configuration"]["mode"], request: Api["Ask"], signal: AbortSignal,
  onProgress: (event: Progress) => void,
) {
  const csrf = await csrfFor(account);
  const current = await getJson("/api/v1/assistant/config");
  if (current.mode !== mode) throw new IdentityRequestError(0, "AI_MODE_CHANGED");
  if (!current.available) throw new IdentityRequestError(0, "AI_UNAVAILABLE");
  signal.throwIfAborted();
  const response = await fetch("/api/v1/assistant/messages", {
    method: "POST", cache: "no-store", credentials: "same-origin", redirect: "error",
    signal: AbortSignal.any([signal, AbortSignal.timeout(65_000)]),
    headers: {
      "Content-Type": "application/json", "X-CSRF-Token": csrf,
      Accept: "text/event-stream, application/problem+json",
    },
    body: JSON.stringify(request),
  });
  if (!response.ok) {
    const problem = await response.json().catch(() => undefined);
    throw new IdentityRequestError(response.status, problem?.code);
  }
  if (!response.body || response.headers.get("content-type")?.split(";")[0] !== "text/event-stream") {
    return interrupted();
  }
  return readAnswer(response.body, request, onProgress);
}
