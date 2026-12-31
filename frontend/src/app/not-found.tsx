import Link from "next/link";

export default function MissingPage() {
  return <main id="main-content" tabIndex={-1} className="shell public-main">
    <div className="empty">
      <h1 className="heading">Страница не найдена</h1>
      <p className="muted">Проверьте адрес или продолжите поиск жилья в каталоге.</p>
      <Link href="/catalog" className="btn btn-primary">В каталог</Link>
    </div>
  </main>;
}
