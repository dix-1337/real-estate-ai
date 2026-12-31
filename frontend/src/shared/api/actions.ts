import { bootstrap, IdentityRequestError, submit } from "./identity-client";

export async function csrfFor(expected: string | null) {
  const session = await bootstrap();
  if ((session.account?.id ?? null) !== expected || (session.kind === "account" && !session.account)) {
    window.location.reload();
    throw new Error("Session changed");
  }
  return session.csrf_token;
}

export async function change(
  expected: string | null, path: string, body: object = {}, method = "POST",
) {
  return submit(path, body, await csrfFor(expected), method);
}

export function messageFor(error: unknown) {
  if (error instanceof IdentityRequestError) {
    switch (error.code) {
      case "PROPERTY_NOT_AVAILABLE": return "Объект больше недоступен. Обновите каталог.";
      case "VIEWING_EXISTS": return "На этот объект уже есть активная заявка.";
      case "DEMO_MEDIA_MISSING": return "Фотографии ещё не загружены. Запустите импорт демоданных.";
      case "AI_UNAVAILABLE": return "Консультант временно недоступен. Вы можете открыть каталог.";
      case "AI_MODE_CHANGED": return "Режим консультанта изменился. Вопрос не отправлен. Обновите страницу.";
      case "AI_BUSY": return "Дождитесь окончания предыдущего ответа.";
      case "AI_STREAM_INTERRUPTED": return "Поток прервался. Проверьте результат в диалоге.";
      case "AI_REQUEST_FAILED": return "Не удалось получить ответ. Каталог остаётся доступным.";
      case "KNOWLEDGE_UNAVAILABLE": return "База знаний недоступна. Поиск жилья остаётся доступным.";
      case "AUTH_REQUIRED": return "Сессия истекла. Обновите страницу.";
      case "AI_QUOTA_EXCEEDED": return "Лимит сообщений исчерпан. Каталог остаётся доступным.";
    }
    if (error.status === 401 || error.status === 403) return "Сессия изменилась. Обновите страницу.";
    if (error.status === 404) return "Запись не найдена или больше недоступна.";
    if (error.status === 409) return "Запись изменилась. Обновите страницу и проверьте данные.";
    if (error.status === 422) return "Проверьте заполненные поля и диапазоны значений.";
    if (error.status === 429) return "Слишком много запросов. Попробуйте позже.";
  }
  return "Не удалось связаться с сервисом. Проверьте соединение и попробуйте снова.";
}
