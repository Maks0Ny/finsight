import { Icon } from "../Icon/Icon";
import styles from "./Pagination.module.css";

type PaginationProps = {
  total: number;
  page: number;
  pageSize: number;
  onChange: (page: number) => void;
};

export function Pagination({ total, page, pageSize, onChange }: PaginationProps) {
  const count = Math.ceil(total / pageSize);
  if (count < 2) return null;
  const start = (page - 1) * pageSize + 1;
  const end = Math.min(page * pageSize, total);

  return (
    <nav className={styles.nav} aria-label="Страницы">
      <span>{start.toLocaleString("ru-RU")}–{end.toLocaleString("ru-RU")} из {total.toLocaleString("ru-RU")}</span>
      <div>
        <button type="button" className="icon-button" disabled={page <= 1}
          aria-label="Предыдущая страница" onClick={() => onChange(page - 1)}>
          <Icon name="back" size={18} />
        </button>
        {count > 7 ? (
          <form key={page} onSubmit={event => {
            event.preventDefault();
            const target = Number(new FormData(event.currentTarget).get("page"));
            if (target !== page) onChange(target);
          }}>
            <input name="page" type="number" min={1} max={count} defaultValue={page}
              required aria-label="Номер страницы" />
            <span>из {count.toLocaleString("ru-RU")}</span>
            <button type="submit" className="icon-button" aria-label="Перейти на страницу" title="Перейти на страницу">
              <Icon name="check" size={16} />
            </button>
          </form>
        ) : <span aria-live="polite">{page} / {count}</span>}
        <button type="button" className="icon-button" disabled={page >= count}
          aria-label="Следующая страница" onClick={() => onChange(page + 1)}>
          <Icon name="next" size={18} />
        </button>
      </div>
    </nav>
  );
}
