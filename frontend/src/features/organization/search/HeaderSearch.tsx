import type { FormEvent } from "react";
import { useNavigate } from "react-router";
import { Icon } from "../../../shared/ui/Icon/Icon";
import { useHeaderSearch } from "./useHeaderSearch";
import styles from "./HeaderSearch.module.css";

export function HeaderSearch() {
  const navigate = useNavigate();
  const { isOpen, query, toggleSearch, closeSearch, changeQuery } = useHeaderSearch();

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!query.trim()) return;
    navigate("/datasets?" + new URLSearchParams({ q: query.trim() }));
    closeSearch();
  }

  if (!isOpen) {
    return (
      <button className={styles.openButton} type="button" aria-label="Поиск по датасетам"
        title="Поиск по датасетам" onClick={toggleSearch}>
        <Icon name="search" /><span>Найти датасет</span>
      </button>
    );
  }

  return (
    <form className={styles.search} role="search" onSubmit={handleSubmit}
      onKeyDown={event => { if (event.key === "Escape") closeSearch(); }}
      onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) closeSearch(); }}>
      <input type="search" value={query} placeholder="Название или файл"
        aria-label="Название датасета или файла" maxLength={255} autoFocus
        onChange={event => changeQuery(event.currentTarget.value)} />
      <button className="icon-button" aria-label="Найти" type="submit"><Icon name="search" /></button>
      <button className="icon-button" type="button" aria-label="Закрыть поиск" onClick={closeSearch}>
        <Icon name="close" />
      </button>
    </form>
  );
}
