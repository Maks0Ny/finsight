import { Link, useOutletContext, useSearchParams } from "react-router";
import type { DatasetContext } from "../dataset/DatasetLayout";
import { formatMoney } from "../../entities/transaction/transaction.format";
import { useAnalytics, CashFlowChart, CategoryChart, SummaryCards } from "../../features/analytics/summary";
import { AnalysisFilters } from "../../features/analytics/summary/AnalysisFilters";
import { LoadState } from "../../shared/ui/LoadState/LoadState";
import styles from "./AnalyticsPage.module.css";

export function AnalyticsPage() {
  const { organization, dataset } = useOutletContext<DatasetContext>();
  const [params, setParams] = useSearchParams();
  const filters = new URLSearchParams(params);
  filters.delete("dataset");
  const { data, isLoading, error, reload } = useAnalytics(organization.id, dataset.id, filters.toString());

  function applyFilters(next: URLSearchParams) {
    next.set("dataset", String(dataset.id));
    setParams(next);
  }

  if (!data || isLoading) {
    return (
      <div className="stack">
        <LoadState error={error} reload={reload} />
        {error && <button className="text-button" type="button" onClick={() => applyFilters(new URLSearchParams())}>
          Сбросить фильтры
        </button>}
      </div>
    );
  }

  const { summary, categories, currencies } = data;
  const query = new URLSearchParams(filters);
  query.set("dataset", String(dataset.id));
  query.set("currency", summary.currency ?? "none");
  const flagged = new URLSearchParams(query);
  flagged.set("source_label", "1");

  return (
    <div className="stack">
      <AnalysisFilters filters={filters} currencies={currencies} currency={summary.currency} onApply={applyFilters} />
      {!summary.total ? (
        <div className="panel empty-state">
          <h2>За этот период операций нет</h2>
          <button type="button" className="secondary" onClick={() => applyFilters(new URLSearchParams())}>За весь период</button>
        </div>
      ) : (
        <>
          <SummaryCards summary={summary} />
          <CashFlowChart data={data} />
          <div className={styles.content}>
            <CategoryChart data={data} datasetId={dataset.id} filters={filters} />
            <section className="panel padded">
              <h2>Состав выборки</h2>
              <dl className={styles.list}>
                <dt>Средняя сумма</dt><dd>{formatMoney(summary.average, summary.currency)}</dd>
                <dt>Есть дата</dt><dd>{summary.dated.toLocaleString("ru-RU")}</dd>
                <dt>Есть метка в файле</dt><dd>{summary.labeled.toLocaleString("ru-RU")}</dd>
                <dt>Метка 1</dt><dd>{summary.labeled ? summary.flagged.toLocaleString("ru-RU") : "—"}</dd>
              </dl>
              <p className="muted">Метки взяты из исходного файла. Их значение задаёт автор файла.</p>
              <nav className="actions">
                <Link to={"/transactions?" + query}>Все операции</Link>
                {summary.flagged > 0 && <Link to={"/transactions?" + flagged}>Только отмеченные</Link>}
              </nav>
            </section>
          </div>
          <section className={`panel ${styles.breakdown}`}>
            <header><h2>Категории с наибольшим оборотом</h2><p className="muted">До 10 категорий за выбранный период</p></header>
            <div className="table-wrapper">
              <table className="data-table compact-table">
                <thead>
                  <tr><th>Категория</th><th className="numeric">Операции</th><th className="numeric">Поступления</th>
                    <th className="numeric">Расходы</th><th className="numeric">Оборот</th></tr>
                </thead>
                <tbody>
                  {categories.map(item => (
                    <tr key={item.category || ""}>
                      <td data-label="Категория">{item.category || "Без категории"}</td>
                      <td data-label="Операции" className="numeric">{item.count.toLocaleString("ru-RU")}</td>
                      <td data-label="Поступления" className="numeric">{formatMoney(item.income, summary.currency)}</td>
                      <td data-label="Расходы" className="numeric">{formatMoney(item.expense, summary.currency)}</td>
                      <td data-label="Оборот" className="numeric">{formatMoney(item.volume, summary.currency)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
