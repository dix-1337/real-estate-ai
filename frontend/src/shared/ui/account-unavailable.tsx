export function AccountUnavailable() {
  return <main id="main-content" tabIndex={-1} className="shell public-main">
    <div className="empty" role="alert">
      <h1 className="heading">Не удалось проверить сессию</h1>
      <p className="muted">Сервис временно недоступен. Обновите страницу через минуту.</p>
    </div>
  </main>;
}
