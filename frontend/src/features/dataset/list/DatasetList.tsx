import { useRef } from "react";
import { Link, useSearchParams } from "react-router";
import { datasetStatuses, formatDate, formatFileSize } from "../../../entities/dataset/dataset.format";
import { Icon } from "../../../shared/ui/Icon/Icon";
import { Pagination } from "../../../shared/ui/Pagination/Pagination";
import { useCurrentOrganization } from "../../organization/context";
import { useDatasetList } from "./useDatasetList";
import { ArchiveButton } from "../details/ArchiveButton";
import { DatasetStatus } from "./DatasetStatus";
import type { DatasetListProps } from "./datasetList.types";
import styles from "./datasetList.module.css";

const PAGE_SIZE = 10;

export function DatasetList({ organizationId, refreshKey, onDatasetSelect }: DatasetListProps) {
  const { selectedOrganization, role } = useCurrentOrganization();
  const [params, setParams] = useSearchParams();
  const archived = role === "owner" && params.get("archive") === "1";
  const { datasets, isLoading, error, reload } = useDatasetList(organizationId, refreshKey, archived);
  const listStart = useRef<HTMLElement>(null);
  const query = params.get("q") || "";
  const status = params.get("status") || "";
  const filtered = datasets.filter(dataset => {
    const text = `${dataset.name} ${dataset.original_filename}`.toLowerCase();
    return (!status || dataset.status === status) && text.includes(query.trim().toLowerCase());
  });
  const last = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const page = Math.min(last, Math.max(1, Math.floor(Number(params.get("page"))) || 1));
  const start = (page - 1) * PAGE_SIZE;

  function changeFilter(name: string, value: string) {
    const next = new URLSearchParams(params);
    if (name !== "page") next.delete("page");
    if (value) next.set(name, value);
    else next.delete(name);
    setParams(next, { replace: true });
  }

  return (
    <section className={`panel ${styles.list}`} ref={listStart}>
      <header className={styles.header}>
        <div className="actions">
          <h2>{archived ? "Архив" : "Датасеты"} · {datasets.length}</h2>
          {role === "owner" && (
            <button type="button" className="text-button" onClick={() => setParams(archived ? {} : { archive: "1" })}>
              {archived ? "К датасетам" : "Открыть архив"}
            </button>
          )}
        </div>
        <div className={styles.filters}>
          <input type="search" value={query} aria-label="Поиск датасета" placeholder="Название или файл"
            onChange={event => changeFilter("q", event.target.value)} />
          <select value={status} aria-label="Статус датасета" onChange={event => changeFilter("status", event.target.value)}>
            <option value="">Все статусы</option>
            {Object.entries(datasetStatuses).map(([key, title]) => <option key={key} value={key}>{title}</option>)}
          </select>
          <button type="button" className="icon-button" onClick={reload}
            title="Обновить список" aria-label="Обновить датасеты" disabled={isLoading}>
            <Icon name="refresh" />
          </button>
        </div>
      </header>
      {isLoading ? <p className="empty-state" role="status">Загружаем датасеты…</p> : error ? (
        <div className="empty-state">
          <p role="alert">{error}</p>
          <button type="button" className="secondary" onClick={reload}>Повторить</button>
        </div>
      ) : !filtered.length ? (
        <div className="empty-state">
          <Icon name="datasets" size={31} />
          <h3>{query || status ? "Совпадений нет" : archived ? "Архив пуст" : "Датасетов пока нет"}</h3>
          {query || status ? <button className="secondary" type="button" onClick={() => setParams(archived ? { archive: "1" } : {})}>Сбросить фильтры</button>
            : <p>{archived ? "Здесь можно восстановить архивные датасеты." : "Здесь появятся файлы CSV и XML вашей организации."}</p>}
        </div>
      ) : (
        <>
          <div className="table-wrapper">
            <table className={`data-table ${styles.table}`}>
              <thead>
                <tr>
                  <th>Название и файл</th><th>Статус</th><th>Размер</th>
                  <th className="numeric">Операции</th><th>Загружен</th><th aria-label="Действия" />
                </tr>
              </thead>
              <tbody>
                {filtered.slice(start, start + PAGE_SIZE).map(dataset => (
                  <tr key={dataset.id}>
                    <td>
                      {archived ? <strong>{dataset.name}</strong> :
                        <Link to={`/datasets/${dataset.id}`} onClick={() => onDatasetSelect?.(dataset)}>{dataset.name}</Link>}
                      <small>{dataset.original_filename}</small>
                    </td>
                    <td><DatasetStatus status={dataset.status} /></td>
                    <td>{formatFileSize(dataset.file_size_bytes)}</td>
                    <td className="numeric">{dataset.imported_rows.toLocaleString("ru-RU")}</td>
                    <td><time dateTime={dataset.created_at}>{formatDate(dataset.created_at, selectedOrganization?.timezone)}</time></td>
                    <td>
                      {archived ? <ArchiveButton dataset={dataset} onChanged={reload} /> :
                      <Link to={`/datasets/${dataset.id}`} className={styles.open} aria-label={`Открыть ${dataset.name}`}>
                        <Icon name="next" size={18} />
                      </Link>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination total={filtered.length} pageSize={PAGE_SIZE} page={page}
            onChange={value => {
              changeFilter("page", String(value));
              listStart.current?.scrollIntoView();
            }} />
        </>
      )}
    </section>
  );
}
