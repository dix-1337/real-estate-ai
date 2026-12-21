import { useRef } from "react";

import { PropertyCard } from "@/entities/property/card";
import type { components } from "@/shared/api/schema";
import { Icon } from "@/shared/ui/icon";

type Turn = components["schemas"]["Turn"];

export function Reply({ turn, clientId }: { turn: Turn; clientId?: string | null }) {
  const cards = useRef<HTMLDivElement>(null);
  const items = turn.answer?.listings ?? [];
  function move(direction: number) {
    if (!cards.current) return;
    cards.current.scrollBy({ left: (cards.current.firstElementChild!.clientWidth + 14) * direction });
  }

  return <div className="thread-turn">
    <p className="question">{turn.question}</p>
    <div className="speaker"><Icon name="ai" size={18} />
      {turn.mode === "demo" ? "Консультант · Демо" : "AI-консультант"}
    </div>
    {!turn.answer ? <p className="muted">{turn.status === "running"
      ? "Подготовка ответа ещё идёт." : "На этот вопрос не удалось ответить."}</p> : <>
      <p className="reply-text">{turn.answer.text}</p>
      {items.length > 0 && <>
        {items.length > 1 && <div className="inline-actions justify-between text-sm muted">
          <span>Вариантов в подборке — {items.length}</span>
          <div className="inline-actions">
            <button type="button" className="btn btn-soft" aria-label="Предыдущий вариант"
              onClick={() => move(-1)}><span className="rotate-180"><Icon name="arrow" size={17} /></span></button>
            <button type="button" className="btn btn-soft" aria-label="Следующий вариант"
              onClick={() => move(1)}><Icon name="arrow" size={17} /></button>
          </div>
        </div>}
        <div className="chat-cards" ref={cards}>
          {items.map((item, index) => <div key={item.id}>
            <PropertyCard item={item} clientId={clientId} />
            {items.length > 1 && <span className="variant">№ {index + 1}</span>}
          </div>)}
        </div>
      </>}
      {turn.answer.sources?.map(source => <details className="citation" key={source.id}>
        <summary>Источник · {source.title}</summary>
        <p>{source.body}</p>
        <div className="muted text-sm">
          {source.url ? <a href={source.url} target="_blank" rel="noopener noreferrer"
            className="text-link">{source.source} ↗</a> : source.source}
          <span>Проверено {source.checked_on.split("-").reverse().join(".")}</span>
        </div>
      </details>)}
    </>}
  </div>;
}
