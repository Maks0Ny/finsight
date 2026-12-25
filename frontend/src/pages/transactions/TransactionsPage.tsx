import { useEffect, useRef, useState } from "react";
import { useOutletContext, useSearchParams } from "react-router";
import type { DatasetContext } from "../dataset/DatasetLayout";
import { useCurrentOrganization } from "../../features/organization/context";
import { TransactionTable, getFilters, useTransactions } from "../../features/transactions/list";
import { TransactionFilters } from "../../features/transactions/filters/TransactionFilters";
import { SummaryCards } from "../../features/analytics/summary/SummaryCards";
import { useExportReport } from "../../features/reports/export";
import { FormError } from "../../shared/ui/FormError/FormError";
import { Icon } from "../../shared/ui/Icon/Icon";
import { LoadState } from "../../shared/ui/LoadState/LoadState";
import { Pagination } from "../../shared/ui/Pagination/Pagination";
import styles from "./TransactionsPage.module.css";

export function TransactionsPage() {
  const { dataset, organization } = useOutletContext<DatasetContext>();
  const { role } = useCurrentOrganization();
  const [params, setParams] = useSearchParams();
  const filters = getFilters(params);
  const query = new URLSearchParams(filters);
  query.set("sort", params.get("sort") || "row");
  query.set("page_size", params.get("page_size") || "25");
  query.set("page", params.get("page") || "1");
  const { data, isLoading, error, reload } = useTransactions(organization.id, dataset.id, query.toString());
  const report = useExportReport(organization.id, dataset.id);
  const [edited, setEdited] = useState(false);
  const listStart = useRef<HTMLDivElement>(null);
  const scrollAfterLoad = useRef(false);

  useEffect(() => {
    if (data && scrollAfterLoad.current) {
      listStart.current?.scrollIntoView();
      scrollAfterLoad.current = false;
    }
  }, [data]);

  function changeParam(key: string, value: string) {
    if (key === "page") scrollAfterLoad.current = true;
    const next = new URLSearchParams(params);
    if (key !== "page") next.delete("page");
    next.set(key, value);
    setParams(next);
  }

  function applyFilters(next: URLSearchParams) {
    setEdited(false);
    next.set("dataset", String(dataset.id));
    if (params.has("sort")) next.set("sort", params.get("sort")!);
    if (params.has("page_size")) next.set("page_size", params.get("page_size")!);
    setParams(next);
  }

  if (!data) {
    return (
      <div className="stack">
        <LoadState error={error} reload={reload} message="Загружаем транзакции…" />
        {error && <button className="text-button" onClick={() => setParams({ dataset: String(dataset.id) })}>
          Сбросить фильтры
        </button>}
      </div>
    );
  }

  const { summary, categories, currencies, items, page, page_size } = data;
  return (
    <div className="stack">
      <SummaryCards summary={summary} />
      <section className={`panel ${styles.list}`} aria-busy={isLoading}>
        <div className={styles.heading}>
          <div>
            <h2>Операции</h2>
            <p className="muted">
              {summary.labeled ? `С меткой 1 · ${summary.flagged.toLocaleString("ru-RU")} из ${summary.labeled.toLocaleString("ru-RU")}` : "В выборке нет исходных меток"}
            </p>
          </div>
          {(role === "owner" || role === "analyst") && (
            <button type="button" className="secondary" onClick={() => report.download("transactions", filters)}
              disabled={edited || isLoading || report.isLoading || !summary.total}>
              <Icon name="download" size={17} />{report.isLoading ? "Подготовка…" : "Экспорт CSV"}
            </button>
          )}
        </div>
        {report.message && <p className="notice" role="status">{report.message}</p>}
        <FormError message={report.error} />
        <TransactionFilters key={filters.toString()} filters={filters} categories={categories}
          currencies={currencies} onEdit={() => setEdited(true)} onApply={applyFilters} />
        {edited && <p className="notice" role="status">Примените изменения, чтобы обновить таблицу и выгрузку.</p>}
        <div className={styles.options} ref={listStart}>
          <select aria-label="Сортировка" value={query.get("sort")!}
            onChange={event => changeParam("sort", event.target.value)}>
            <option value="row">По порядку в файле</option>
            <option value="newest">Сначала новые</option>
            <option value="oldest">Сначала старые</option>
            <option value="amount_desc">Сначала крупные суммы</option>
            <option value="amount_asc">Сначала малые суммы</option>
          </select>
          <select aria-label="Строк на странице" value={query.get("page_size")!}
            onChange={event => changeParam("page_size", event.target.value)}>
            {[10, 25, 50, 100].map(size => <option key={size} value={size}>По {size}</option>)}
          </select>
        </div>
        {isLoading ? <p role="status" className="empty-state">Обновляем список…</p> : (
          <>
            <TransactionTable organizationId={organization.id} datasetId={dataset.id} transactions={items} timeZone={organization.timezone} />
            {page > 1 && !items.length ? (
              <button className="text-button" type="button" onClick={() => changeParam("page", "1")}>На первую страницу</button>
            ) : (
              <Pagination total={summary.total} page={page} pageSize={page_size}
                onChange={value => changeParam("page", String(value))} />
            )}
          </>
        )}
      </section>
    </div>
  );
}
