"use client";

import Link from "next/link";

export default function PageError({ reset }: { reset: () => void }) {
  return <main id="main-content" tabIndex={-1} className="shell public-main">
    <div className="empty" role="alert">
      <h1 className="heading">Не удалось открыть страницу</h1>
      <p className="muted">Проверьте соединение и попробуйте ещё раз.</p>
      <div className="inline-actions">
        <button type="button" className="btn btn-primary" onClick={reset}>Повторить</button>
        <Link className="btn btn-light" href="/">На главную</Link>
      </div>
    </div>
  </main>;
}
