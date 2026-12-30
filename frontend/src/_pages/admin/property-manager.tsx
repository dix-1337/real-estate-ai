"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";

import {
  deals, demoPhotos, districts, features, price, statusLabels, types, type Feature, type Managed,
} from "@/entities/property/info";
import { PropertyPhoto } from "@/entities/property/photo";
import { change, messageFor } from "@/shared/api/actions";
import type { components } from "@/shared/api/schema";
import { Icon } from "@/shared/ui/icon";

type Status = Managed["status"];
type Fields = components["schemas"]["PropertyFields"];
const actions: Record<Status, string> = {
  draft: "Черновик", active: "Опубликовать", inactive: "Снять с публикации",
  sold: "Отметить проданным", rented: "Отметить сданным", archived: "В архив",
};
const api = "/api/v1/admin/properties";
const library = Array.from({ length: demoPhotos.last - demoPhotos.first + 1 }, (_, i) => demoPhotos.first + i);

function targets(item: Managed): Status[] {
  switch (item.status) {
    case "draft": return ["active"];
    case "active": return ["inactive", item.deal === "sale" ? "sold" : "rented"];
    case "inactive": return ["active", "archived"];
    case "sold": case "rented": return ["archived"];
    default: return [];
  }
}

function Editor({ adminId, item, close, saved }: {
  adminId: string; item: Managed | null; close: () => void; saved: (title: string) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [deal, setDeal] = useState<Fields["deal"]>(item?.deal ?? "rent");
  const [photos, setPhotos] = useState(item?.photos ?? [22, 24, 62]);
  const legacy = item?.photos.filter(id => id < demoPhotos.first) ?? [];
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => { dialog.current?.showModal(); }, []);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    if (!photos.length) return setError("Выберите хотя бы одну фотографию.");
    const form = new FormData(event.currentTarget);
    const value = (key: string) => String(form.get(key) ?? "").trim();
    const flag = (key: string) => value(key) === "" ? null : value(key) === "yes";
    const fields: Fields = {
      title: value("title"), description: value("description"), address: value("address"),
      kind: value("kind") as Fields["kind"], district: value("district") as Fields["district"],
      deal, price: Number(value("price")), area: Number(value("area")), rooms: Number(value("rooms")),
      floor: Number(value("floor")) || null, floors: Number(value("floors")) || null,
      photos, furnished: flag("furnished"), pets: deal === "rent" ? flag("pets") : null,
      parking: flag("parking"), balcony: flag("balcony"),
    };
    setBusy(true);
    setError("");
    try {
      if (item) await change(adminId, api + "/" + item.id, { ...fields, version: item.version }, "PUT");
      else await change(adminId, api, fields);
      saved(item ? "Изменения сохранены" : "Черновик создан");
    } catch (failure) {
      setError(failure instanceof DOMException && failure.name === "TimeoutError"
        ? "Ответ не получен. Перед повторным сохранением проверьте список объектов."
        : messageFor(failure));
      setBusy(false);
    }
  }

  return <dialog ref={dialog} onCancel={event => {
    if (busy) event.preventDefault();
    else close();
  }} className="editor" aria-labelledby="editor-title">
    <form method="post" className="editor-form" aria-busy={busy} onSubmit={save}>
      <div className="section-head">
        <h2 id="editor-title">{item ? "Редактировать объект" : "Новый объект"}</h2>
        <button type="button" className="close-editor" disabled={busy} aria-label="Закрыть" onClick={close}><Icon name="close" /></button>
      </div>
      <fieldset disabled={busy} className="editor-fields form-grid">
        <label>Название<input name="title" defaultValue={item?.title} required minLength={3} maxLength={140} /></label>
        <div className="pairs">
          <label>Сделка<select name="deal" value={deal} onChange={e => setDeal(e.target.value as Fields["deal"])}>
            {Object.entries(deals).map(([v, name]) => <option key={v} value={v}>{name}</option>)}
          </select></label>
          <label>Тип жилья<select name="kind" defaultValue={item?.kind}>
            {Object.entries(types).map(([v, name]) => <option key={v} value={v}>{name}</option>)}
          </select></label>
          <label>Район<select name="district" defaultValue={item?.district}>
            {districts.map(d => <option key={d}>{d}</option>)}
          </select></label>
          <label>Адрес<input name="address" required minLength={3} maxLength={200} defaultValue={item?.address} /></label>
          <label>Цена, BYN{deal === "rent" && "/мес."}
            <input name="price" type="number" min={1} max={999999999} required defaultValue={item?.price} /></label>
          <label>Комнаты<input name="rooms" type="number" min={1} max={30} required defaultValue={item?.rooms} /></label>
          <label>Площадь, м²<input name="area" type="number" min={1} max={10000} step="0.1" required
            defaultValue={item?.area} /></label>
          <div className="pairs">
            <label>Этаж<input name="floor" type="number" min={1} max={100} defaultValue={item?.floor ?? ""} /></label>
            <label>Этажей<input name="floors" type="number" min={1} max={100} defaultValue={item?.floors ?? ""} /></label>
          </div>
          {(Object.keys(features) as Feature[]).map(key =>
            key === "pets" && deal === "sale" ? null :
            <label key={key}>{features[key]}
              <select name={key} defaultValue={item?.[key] == null ? "" : item[key] ? "yes" : "no"}>
                <option value="">Неизвестно</option><option value="yes">Да</option><option value="no">Нет</option>
              </select>
            </label>)}
        </div>
        <label>Описание<textarea name="description" rows={3} required minLength={5} maxLength={3000}
          defaultValue={item?.description} /></label>
        <fieldset>
          <legend className="text-sm font-semibold">До {demoPhotos.perListing} фото · № 1 появится на обложке</legend>
          <div className="thumbs">
            {[...legacy, ...library].map(n =>
              <button type="button" key={n} aria-label={"Фото " + n} aria-pressed={photos.includes(n)}
                disabled={photos.length >= demoPhotos.perListing && !photos.includes(n)}
                onClick={() => setPhotos(photos.includes(n) ? photos.filter(id => id !== n) : [...photos, n])}>
                <PropertyPhoto src={api + "/media/" + n} alt="" />
                {photos.includes(n) && <span>{photos.indexOf(n) + 1}</span>}
              </button>)}
          </div>
        </fieldset>
      </fieldset>
      <div className="editor-footer">
        {error && <p role="alert">{error}</p>}
        <button className="btn btn-primary" disabled={busy}>
          {busy ? "Сохраняем…" : item ? "Сохранить" : "Создать черновик"}
        </button>
      </div>
    </form>
  </dialog>;
}

export function PropertyManager({ items, adminId, children }: {
  items: Managed[]; adminId: string; children: ReactNode;
}) {
  const [selected, setSelected] = useState<Managed | null>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const router = useRouter();
  function saved(message: string) {
    setSelected(undefined);
    setNotice(message);
    setError("");
    router.refresh();
  }
  async function transition(item: Managed, status: Status) {
    if (["archived", "sold", "rented"].includes(status) &&
      !window.confirm(actions[status] + "? Вернуть объект в каталог будет нельзя.")) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await change(adminId, api + "/" + item.id + "/status", { status, version: item.version });
      saved(item.title + " · " + statusLabels[status]);
    } catch (failure) {
      setError(messageFor(failure));
    } finally {
      setBusy(false);
    }
  }

  return <>
    <div className="section-head">
      <h1 className="heading">Управление объектами</h1>
      <button className="btn btn-primary" disabled={busy} onClick={() => setSelected(null)}>
        <Icon name="plus" />Добавить объект
      </button>
    </div>
    {children}
    {selected !== undefined && <Editor item={selected} adminId={adminId}
      close={() => setSelected(undefined)} saved={saved} />}
    {error && <p className="list-feedback" role="alert">{error}</p>}
    {notice && <p role="status" className="notice list-feedback">{notice}</p>}
    {!items.length && <p className="empty">В этой категории объектов нет.</p>}
    <div className="management-list">
      {items.map(item => <article key={item.id} className="managed-row">
        <div className="managed-photo">
          <PropertyPhoto src={api + "/media/" + item.photos[0]} alt="" />
        </div>
        <div className="managed-info">
          <h2>{item.title}</h2>
          <p className="muted">{item.address}</p>
        </div>
        <div className="managed-terms">
          <p>{price(item)}</p>
          <span className="record-status" data-status={item.status}>{statusLabels[item.status]}</span>
        </div>
        <div className="inline-actions">
          {["draft", "active", "inactive"].includes(item.status) &&
            <button className="btn btn-light" disabled={busy} onClick={() => setSelected(item)}>Изменить</button>}
          {targets(item).map(status => <button key={status} disabled={busy}
            className={status === "active" ? "btn btn-primary" : "btn change-status"}
            onClick={() => transition(item, status)}>{actions[status]}</button>)}
        </div>
      </article>)}
    </div>
  </>;
}
