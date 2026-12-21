"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { change, messageFor } from "@/shared/api/actions";
import { getJson } from "@/shared/api/get-json";
import type { components } from "@/shared/api/schema";
import { Icon } from "@/shared/ui/icon";
import { Reply } from "./reply";
import { dialogSchema, sendQuestion } from "./stream";

type Api = components["schemas"];
type Props = {
  accountId: string | null;
  client: boolean;
  config: Api["Configuration"] | null;
  propertyId?: string;
  propertyTitle?: string;
};
type Pending = { question: string; text: string; status: string };
const examples = [
  "Снять квартиру в Минске до 1800 BYN",
  "Расскажи о Первомайском районе",
  "Как записаться на просмотр?",
];
const details = ["Расскажи об этом объекте", "Есть ли балкон?", examples[2]];

export function Assistant({ accountId, client, config, propertyId, propertyTitle }: Props) {
  const [focus, setFocus] = useState(propertyId);
  const [conversation, setConversation] = useState<string>();
  const [turns, setTurns] = useState<Api["Turn"][]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState<Pending>();
  const [error, setError] = useState("");
  const [reading, setReading] = useState(false);
  const [earlier, setEarlier] = useState(false);
  const [mobileHistory, setMobileHistory] = useState(false);
  const [page, setPage] = useState(1);
  const active = useRef<AbortController | null>(null);
  const thread = useRef<HTMLDivElement>(null);
  const query = useQueryClient();
  const historyKey = ["conversations", accountId];
  const history = useQuery({
    queryKey: [...historyKey, page], enabled: client, retry: false, gcTime: 0,
    queryFn: () => getJson("/api/v1/assistant/conversations", "", undefined, {
      query: new URLSearchParams({ page: String(page) }),
    }),
  });
  const welcome = turns.length === 0 && !pending && !reading;
  const running = turns.at(-1)?.status === "running";
  const disabled = !config?.available || !!pending || reading || running;
  const mode = config?.mode === "demo" ? "Демо · без внешней LLM" : config?.available
    ? "Внешняя модель" : "Недоступен";

  useEffect(() => () => active.current?.abort(), []);

  function scrollToLatest() {
    requestAnimationFrame(() => {
      const area = thread.current;
      const latest = area?.lastElementChild;
      if (area && latest instanceof HTMLElement) area.scrollTop = latest.offsetTop;
    });
  }

  function refreshHistory() {
    if (!client) return;
    setPage(1);
    void query.invalidateQueries({ queryKey: historyKey });
  }

  function reset() {
    active.current?.abort();
    active.current = null;
    setReading(false);
    setTurns([]);
    setEarlier(false);
    setFocus(undefined);
    setConversation(undefined);
    setError("");
    setPending(undefined);
    setDraft("");
    setMobileHistory(false);
  }

  async function load(id: string, before?: string) {
    if (!before) reset();
    const task = new AbortController();
    active.current = task;
    setReading(true);
    setError("");
    try {
      const data = dialogSchema.parse(await getJson(
        "/api/v1/assistant/conversations/{conversation_id}", "", undefined, {
          params: { conversation_id: id },
          query: before ? new URLSearchParams({ before }) : undefined,
        },
      ));
      if (task.signal.aborted || data.id !== id) return;
      setConversation(data.id);
      setEarlier(data.has_earlier);
      setTurns(old => before ? [...data.turns, ...old] : data.turns);
      if (!before) scrollToLatest();
    } catch {
      if (!task.signal.aborted) setError("Не удалось открыть диалог. Проверьте соединение и сессию.");
    } finally {
      if (!task.signal.aborted) {
        setReading(false);
        active.current = null;
      }
    }
  }

  async function remove() {
    if (!conversation || active.current || !window.confirm("Удалить этот диалог и все его сообщения?")) return;
    setReading(true);
    try {
      await change(accountId, "/api/v1/assistant/conversations/" + conversation, {}, "DELETE");
      reset();
      refreshHistory();
    } catch (failure) {
      setError(messageFor(failure));
    } finally {
      setReading(false);
    }
  }

  function stop() {
    active.current?.abort();
    active.current = null;
    setPending(undefined);
    setError("Показ ответа остановлен. Обработка запроса могла продолжиться.");
    refreshHistory();
  }

  async function ask(input: string) {
    const message = input.trim();
    if (!message || active.current || disabled) return;
    const task = new AbortController();
    active.current = task;
    setDraft("");
    setError("");
    setMobileHistory(false);
    setPending({ question: message, status: "Читаю вопрос", text: "" });
    scrollToLatest();
    try {
      const turn = await sendQuestion(accountId, {
        request_id: crypto.randomUUID(), message, conversation_id: conversation,
        property_id: conversation ? undefined : focus,
      }, task.signal, event => {
        if (task.signal.aborted) return;
        if (event.type === "started") setConversation(event.conversation_id);
        if (event.type === "status") setPending(old => old && { ...old, status: event.message });
        if (event.type === "text_delta") setPending(old => old && { ...old, text: old.text + event.text });
      });
      if (task.signal.aborted) return;
      setTurns(old => [...old, turn]);
      setFocus(undefined);
      scrollToLatest();
    } catch (failure) {
      if (!task.signal.aborted) {
        setError(messageFor(failure));
        setDraft(message);
      }
    } finally {
      if (!task.signal.aborted) {
        active.current = null;
        setPending(undefined);
        refreshHistory();
      }
    }
  }

  return <section className="chat">
    <div className="chat-heading">
      <h1 className="heading">AI-консультант</h1>
      <span className="tag">{mode}</span>
      <Link href="/catalog" className="text-link">В каталог <Icon name="arrow" size={17} /></Link>
    </div>
    <div className="chat-layout">
      <aside className="chat-sidebar" aria-label="Диалоги">
        <div className="chat-buttons">
          <button type="button" className="btn btn-primary" onClick={reset} disabled={reading}>
            <Icon name="plus" size={18} />Новый диалог
          </button>
          {client && <button type="button" className="btn btn-light history-toggle"
            aria-expanded={mobileHistory} onClick={() => setMobileHistory(!mobileHistory)}>История</button>}
        </div>
        <div className={"history-panel" + (mobileHistory ? " expanded" : "")}>
          {client ? <>
            <h2>История диалогов</h2>
            {history.isError && <p role="alert">Не удалось загрузить историю.</p>}
            {history.isPending && <p className="muted text-sm">Загружаю диалоги…</p>}
            {history.data?.length === 0 && <p className="muted text-sm">Здесь появятся ваши диалоги.</p>}
            {history.data?.map(item => <button key={item.id} className="history-item" type="button"
              disabled={reading} aria-current={item.id === conversation ? "true" : undefined}
              onClick={() => load(item.id)}>
              <span>{item.title}</span><small>{new Date(item.updated_at).toLocaleDateString("ru-RU")}</small>
            </button>)}
            <div className="inline-actions">
              {page > 1 && <button className="text-link" onClick={() => setPage(page - 1)}>Новые</button>}
              {history.data?.length === 30 &&
                <button className="text-link" onClick={() => setPage(page + 1)}>Ранее</button>}
            </div>
          </> : <>
            <h2>Временный диалог</h2>
            <p className="muted text-sm">История доступна только в профиле клиента.</p>
            {!accountId && <Link href="/login" className="text-link mt-3">Войти в аккаунт <Icon name="arrow" size={16} /></Link>}
          </>}
        </div>
      </aside>

      <div className="chat-main">
        {conversation && <div className="thread-tools">
          <button className="text-link" disabled={reading || !!pending}
            onClick={() => load(conversation)}>Обновить диалог</button>
          <button className="muted text-sm" disabled={reading || !!pending || running}
            onClick={remove}>Удалить диалог</button>
        </div>}
        <div ref={thread} className="thread" role="log" aria-label="Переписка" aria-live="polite">
          {welcome && <div className="chat-welcome">
            <span className="chat-mark"><Icon name="ai" size={30} /></span>
            <h2>{focus ? "Обсудим объявление?" : "Какое жильё вы ищете?"}</h2>
            {focus ? <Link className="text-link" href={"/properties/" + focus}>
              {propertyTitle ?? "Открыть объявление"} <Icon name="arrow" size={16} />
            </Link> : <p className="muted">Помогу подобрать жильё в Минске, узнать о районе или записаться на просмотр.</p>}
            {config?.available && <div className="starters">
              {(focus ? details : examples).map((text, index) => <button key={text} type="button"
                onClick={() => ask(text)}>
                <Icon name={index === 0 ? "home" : index === 1 ? "pin" : "check"} size={19} />
                {text}<Icon name="arrow" size={17} />
              </button>)}
            </div>}
          </div>}
          {conversation && earlier && <button className="text-link mx-auto"
            disabled={!!pending || reading} onClick={() => load(conversation, turns[0].request_id)}>
            Загрузить предыдущие сообщения
          </button>}
          {reading && <p className="muted">Загружаю…</p>}
          {turns.map(turn => <Reply key={turn.request_id} turn={turn}
            clientId={client ? accountId : accountId ? null : undefined} />)}
          {pending && <div className="thread-turn">
            <p className="question">{pending.question}</p>
            <p className="speaker"><Icon name="ai" size={18} />{pending.status}…</p>
            <p className="reply-text">{pending.text}</p>
          </div>}
        </div>
        <div className="composer-wrap">
          {!config?.available && <p role="alert">Консультант временно недоступен. Перейдите в каталог.</p>}
          {error && <p role="alert">{error}</p>}
          <form className="composer" onSubmit={event => { event.preventDefault(); void ask(draft); }}>
            <textarea rows={2} placeholder="Район, бюджет, число комнат или ваш вопрос"
              disabled={disabled} aria-label="Сообщение" value={draft} maxLength={800}
              onChange={event => setDraft(event.target.value)} onKeyDown={event => {
                if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                  event.preventDefault();
                  void ask(draft);
                }
              }} />
            {pending ? <button className="btn btn-dark" type="button" onClick={stop} aria-label="Остановить">
              <Icon name="close" />
            </button> : <button className="btn btn-primary" type="submit"
              aria-label="Отправить" disabled={disabled || !draft.trim()}><Icon name="send" /></button>}
          </form>
          <p className="privacy-note">Объявления демонстрационные. {config?.mode === "real" &&
            "Вопрос обрабатывает внешний провайдер. "}Не указывайте личные данные.</p>
        </div>
      </div>
    </div>
  </section>;
}
