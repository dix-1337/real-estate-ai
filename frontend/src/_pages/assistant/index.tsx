"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { change, messageFor } from "@/shared/api/actions";
import { ApiError, getJson } from "@/shared/api/get-json";
import type { components } from "@/shared/api/schema";
import { Icon } from "@/shared/ui/icon";
import { useHydrated } from "@/shared/ui/use-hydrated";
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
  const hydrated = useHydrated();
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
  const restoredRequest = useRef<string | null>(null);
  const followStream = useRef(true);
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
  const disabled = !hydrated || !config?.available || !!pending || reading || running;
  const mode = config?.mode === "demo" ? "Демо · без внешней LLM" : config?.available
    ? "Внешняя модель" : "Недоступен";

  useEffect(() => () => active.current?.abort(), []);

  useEffect(() => {
    const area = thread.current;
    if (pending?.text && area && followStream.current) area.scrollTop = area.scrollHeight;
  }, [pending?.text]);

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
    restoredRequest.current = null;
    setDraft("");
    setMobileHistory(false);
  }

  async function load(id: string, before?: string) {
    if (active.current || reading) return;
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
      if (task.signal.aborted) return;
      if (data.id !== id) throw new Error("Unexpected conversation");
      if (conversation !== id) setFocus(undefined);
      if (conversation !== id || data.turns.some(turn =>
        turn.request_id === restoredRequest.current && turn.status === "completed")) {
        restoredRequest.current = null;
        setDraft("");
      }
      setMobileHistory(false);
      setConversation(data.id);
      setEarlier(data.has_earlier);
      setTurns(old => before ? [...data.turns, ...old] : data.turns);
      if (!before) scrollToLatest();
    } catch (failure) {
      if (task.signal.aborted) return;
      if (failure instanceof ApiError && "status" in failure.failure) {
        const { status } = failure.failure;
        if (status === 401 || status === 403) {
          reset();
          query.clear();
          window.location.reload();
          return;
        }
        if (status === 404) {
          if (id === conversation) reset();
          refreshHistory();
        }
      }
      setError("Не удалось открыть диалог. Проверьте соединение и сессию.");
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
    if (!message || active.current || disabled || !config) return;
    const task = new AbortController();
    active.current = task;
    const requestId = crypto.randomUUID();
    restoredRequest.current = null;
    setDraft("");
    setError("");
    setMobileHistory(false);
    followStream.current = true;
    setPending({ question: message, status: "Читаю вопрос", text: "" });
    scrollToLatest();
    try {
      const turn = await sendQuestion(accountId, config.mode, {
        request_id: requestId, message, conversation_id: conversation,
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
      if (followStream.current) scrollToLatest();
    } catch (failure) {
      if (!task.signal.aborted) {
        setError(messageFor(failure));
        restoredRequest.current = requestId;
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

  return <section className="chat" aria-labelledby="assistant-heading">
    <aside className="chat-sidebar" aria-label="Диалоги">
      <div className="chat-heading">
        <h1 id="assistant-heading">AI-консультант</h1>
        <span className="chat-mode">{mode}</span>
      </div>
      <div className="chat-buttons">
        <button type="button" className="btn btn-primary" onClick={reset} disabled={!hydrated || reading}
          aria-label="Новый диалог" title="Новый диалог">
          <Icon name="plus" size={18} />Новый диалог
        </button>
        {client && <button type="button" className="history-toggle btn btn-light" aria-label="История" title="История"
          aria-controls="history" aria-expanded={mobileHistory} onClick={() => setMobileHistory(!mobileHistory)}>
          <Icon name="history" size={18} />История
        </button>}
      </div>
      <div id="history" className={"history-panel" + (mobileHistory ? " expanded" : "")}>
        {client ? <>
          <h2>История диалогов</h2>
          {history.isError && <p role="alert">Не удалось загрузить историю.</p>}
          {history.isPending && <p className="muted text-sm">Загружаю диалоги…</p>}
          {history.data?.length === 0 && <p className="muted text-sm">Здесь появятся ваши диалоги.</p>}
          {history.data?.map(item => <button key={item.id} className="history-item" type="button"
            disabled={reading || !!pending} aria-current={item.id === conversation ? "true" : undefined}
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
      <Link href="/catalog" className="text-link browse-link">В каталог <Icon name="arrow" size={17} /></Link>
    </aside>

    <div className="chat-main">
      {conversation && <div className="thread-tools">
        <button disabled={reading || !!pending} onClick={() => load(conversation)}>
          <Icon name="refresh" size={16} />Обновить диалог
        </button>
        <button disabled={reading || !!pending || running} onClick={remove}>
          <Icon name="trash" size={16} />Удалить диалог
        </button>
      </div>}
      <div ref={thread} className="thread" role="log" aria-label="Переписка" aria-live="polite"
        tabIndex={0} onScroll={event => {
          const area = event.currentTarget;
          if (pending) followStream.current = area.scrollHeight - area.scrollTop - area.clientHeight < 48;
        }}>
        {welcome && <div className="chat-welcome">
          <h2>{focus ? "Обсудим объявление?" : "Какое жильё вы ищете?"}</h2>
          {focus ? <Link className="text-link" href={"/properties/" + focus}>
            {propertyTitle ?? "Открыть объявление"} <Icon name="diagonal" size={18} />
          </Link> : <p className="muted">Расскажите о районе, бюджете и пожеланиях.
            Я подберу варианты в Минске и подскажу, как записаться на просмотр.</p>}
          {config?.available && <div className="starters">
            {(focus ? details : examples).map((text, index) => <button key={text} type="button" disabled={disabled}
              onClick={() => ask(text)}>
              <Icon name={index === 0 ? "home" : index === 1 ? focus ? "rooms" : "pin" : "book"} size={20} />
              {text}<Icon name="diagonal" size={18} />
            </button>)}
          </div>}
        </div>}
        {conversation && earlier && <button className="text-link mx-auto"
          disabled={!!pending || reading} onClick={() => load(conversation, turns[0].request_id)}>
          Загрузить предыдущие сообщения
        </button>}
        {reading && <p className="muted" role="status">Загружаю…</p>}
        {turns.map(turn => <Reply key={turn.request_id} turn={turn}
          clientId={client ? accountId : accountId ? null : undefined} />)}
        {pending && <div className="thread-turn" aria-busy="true">
          <p className="question">{pending.question}</p>
          <p className="speaker pending"><Icon name="ai" size={18} />{pending.status}…</p>
          <p className="reply-text">{pending.text}</p>
        </div>}
      </div>
      <div className="composer-wrap">
        {!config?.available && <p role="alert">Консультант временно недоступен.{" "}
          <Link className="underline" href="/catalog">Перейдите в каталог</Link>.</p>}
        {error && <p role="alert">{error}</p>}
        <form className="composer" onSubmit={event => { event.preventDefault(); void ask(draft); }}>
          <textarea rows={2} placeholder="Сообщение консультанту"
            disabled={disabled} aria-label="Сообщение" aria-describedby="chat-privacy" value={draft} maxLength={800}
            onChange={event => {
              restoredRequest.current = null;
              setDraft(event.target.value);
            }} onKeyDown={event => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                void ask(draft);
              }
            }} />
          {pending ? <button className="btn btn-dark" type="button" onClick={stop} aria-label="Остановить">
            <Icon name="stop" filled />
          </button> : <button className="btn btn-primary" type="submit"
            aria-label="Отправить" disabled={disabled || !draft.trim()}><Icon name="send" size={22} /></button>}
        </form>
        <p id="chat-privacy" className="privacy-note">Объявления демонстрационные. {config?.mode === "real" &&
          "Вопрос обрабатывает внешний провайдер. "}Не указывайте личные данные.</p>
      </div>
    </div>
  </section>;
}
