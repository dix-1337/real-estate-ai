import { useEffect, useRef, useState } from "react";

import { PropertyCard } from "@/entities/property/card";
import type { components } from "@/shared/api/schema";
import { Icon } from "@/shared/ui/icon";

type Turn = components["schemas"]["Turn"];

function Recommendations({ items, clientId }: {
  items: components["schemas"]["Listing"][]; clientId?: string | null;
}) {
  const cards = useRef<HTMLDivElement>(null);
  const [edges, setEdges] = useState({ start: true, end: false });

  useEffect(() => {
    const row = cards.current;
    if (!row || items.length < 2) return;
    function update() {
      if (!row) return;
      const start = row.scrollLeft < 2;
      const end = row.scrollLeft + row.clientWidth >= row.scrollWidth - 2;
      setEdges(old => old.start === start && old.end === end ? old : { start, end });
    }
    const observer = new ResizeObserver(update);
    observer.observe(row);
    row.addEventListener("scroll", update);
    return () => {
      observer.disconnect();
      row.removeEventListener("scroll", update);
    };
  }, [items.length]);

  function move(direction: number) {
    const row = cards.current;
    const first = row?.children[0];
    const second = row?.children[1];
    if (row && first instanceof HTMLElement && second instanceof HTMLElement) {
      row.scrollBy({ left: (second.offsetLeft - first.offsetLeft) * direction });
    }
  }

  return <div className="recommendations">
    {items.length > 1 && <div className="variant-nav">
      <span>Вариантов в подборке — {items.length}</span>
      {!(edges.start && edges.end) && <div className="inline-actions">
        <button type="button" disabled={edges.start} aria-label="Предыдущий вариант" onClick={() => move(-1)}>
          <Icon name="back" size={18} />
        </button>
        <button type="button" disabled={edges.end} aria-label="Следующий вариант" onClick={() => move(1)}>
          <Icon name="arrow" size={18} />
        </button>
      </div>}
    </div>}
    <div className="chat-cards" ref={cards} role="group" aria-label="Подборка объектов">
      {items.map((item, index) => <div key={item.id}>
        {items.length > 1 && <span className="variant">№ {index + 1}</span>}
        <PropertyCard item={item} clientId={clientId} />
      </div>)}
    </div>
  </div>;
}

export function Reply({ turn, clientId }: { turn: Turn; clientId?: string | null }) {
  const items = turn.answer?.listings ?? [];
  return <div className="thread-turn">
    <p className="question">{turn.question}</p>
    <div className="speaker"><Icon name="ai" size={18} />
      {turn.mode === "demo" ? "Консультант · Демо" : "AI-консультант"}
    </div>
    {!turn.answer ? <p className="muted">{turn.status === "running"
      ? "Подготовка ответа ещё идёт." : "На этот вопрос не удалось ответить."}</p> : <>
      <p className="reply-text">{turn.answer.text}</p>
      {items.length > 0 && <Recommendations items={items} clientId={clientId} />}
      {turn.answer.sources?.map(source => <details className="citation" key={source.id}>
        <summary>
          <Icon name="book" size={18} />
          <span>Источник · {source.title}</span>
          <Icon name="chevron" size={17} />
        </summary>
        <p>{source.body}</p>
        <div className="citation-meta">
          {source.url ? <a href={source.url} target="_blank" rel="noopener noreferrer"
            className="text-link">{source.source} <Icon name="diagonal" size={15} /></a> : source.source}
          <span>Проверено {source.checked_on.split("-").reverse().join(".")}</span>
        </div>
      </details>)}
    </>}
  </div>;
}
