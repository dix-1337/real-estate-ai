// @vitest-environment node
import { expect, test, vi } from "vitest";

import { readAnswer } from "./stream";

const request = { request_id: crypto.randomUUID(), message: "Подбери жильё" };
const conversation = crypto.randomUUID();
const started = { type: "started", conversation_id: conversation };
const delta = { type: "text_delta", text: "Две квартиры в Минске" };
const turn = {
  ...request, question: request.message, created_at: "2026-12-21T11:25:00.123456Z",
  mode: "demo", status: "completed", answer: { text: delta.text, listings: [], sources: [] },
};
const end = { type: "completed", turn: {
  request_id: turn.request_id, question: turn.question, created_at: turn.created_at,
  mode: turn.mode, status: turn.status, answer: turn.answer,
} };

function fragmented(events: object[], split = false) {
  const data = new TextEncoder().encode(events.map(event =>
    "data: " + JSON.stringify({ request_id: request.request_id, ...event }) + "\r\n\r\n",
  ).join(""));
  return new ReadableStream<Uint8Array>({
    start(controller) {
      if (split) {
        for (const byte of data) controller.enqueue(new Uint8Array([byte]));
      } else controller.enqueue(data);
      controller.close();
    },
  });
}

test("decodes UTF-8 across chunks and requires a committed turn", async () => {
  const receive = vi.fn();
  const result = await readAnswer(fragmented([
    started, { type: "status", message: "Поиск" }, delta, end,
  ], true), request, receive);
  expect(receive).toHaveBeenCalledTimes(3);
  expect(result).toEqual(end.turn);
});

test("handles a controlled failure without reporting completion", async () => {
  const data = fragmented([started, { type: "error", code: "AI_UNAVAILABLE" }]);
  await expect(readAnswer(data, request, vi.fn())).rejects.toMatchObject({ code: "AI_UNAVAILABLE" });
});

test("accepts legacy and new photo IDs while retaining the per-listing limit", async () => {
  function answerWithPhotos(photos: number[]) {
    const listing = {
      id: crypto.randomUUID(), title: "Квартира", description: "Демо", address: "ул. Тихая, 1",
      kind: "apartment", deal: "rent", district: "Центральный", price: 1450, rooms: 2, area: 50, photos,
    };
    const answer = { ...turn.answer, listings: [listing] };
    const data = fragmented([started, delta, { ...end, turn: { ...end.turn, answer } }]);
    return readAnswer(data, request, vi.fn());
  }
  const photos = [73, 10, 1];
  const result = await answerWithPhotos(photos);
  expect(result.answer?.listings?.[0].photos).toEqual(photos);
  for (const invalid of [[74], [10, 11, 12, 13, 14, 15, 16, 17, 18, 19]]) {
    await expect(answerWithPhotos(invalid)).rejects.toMatchObject({ code: "AI_STREAM_INTERRUPTED" });
  }
});

test("rejects truncation, mismatched streams, unknown events and untrusted links", async () => {
  const badSource = { id: crypto.randomUUID(), title: "Источник", checked_on: "2026-12-21",
    body: "Текст", source: "Справка", url: "javascript:alert(1)" };
  for (const frames of [
    [started, delta],
    [started, { ...delta, request_id: crypto.randomUUID() }, end],
    [started, { type: "execute", action: "delete" }, end],
    [started, { ...delta, text: "Другой текст" }, end],
    [started, delta, { ...end, turn: { ...end.turn, answer: { ...turn.answer, sources: [badSource] } } }],
    [started, delta, { ...end, turn: { ...end.turn, answer: { ...turn.answer, listings: [{ id: "fake" }] } } }],
  ]) {
    await expect(readAnswer(fragmented(frames), request, vi.fn()))
      .rejects.toMatchObject({ code: "AI_STREAM_INTERRUPTED" });
  }
});
