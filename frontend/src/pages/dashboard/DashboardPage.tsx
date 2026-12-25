import { Link, useOutletContext, useSearchParams } from "react-router";
import type { DatasetContext } from "../dataset/DatasetLayout";
import { modelNames } from "../../entities/experiment/experiment.types";
import { useExperiments } from "../../features/experiments/run";
import { jobActive } from "../../shared/api/worker";
import { currencyLabel } from "../../entities/transaction/transaction.format";
import { useAnalytics, CashFlowChart, CategoryChart, SummaryCards } from "../../features/analytics/summary";
import { useTransactions, TransactionTable } from "../../features/transactions/list";
import { LoadState } from "../../shared/ui/LoadState/LoadState";
import { Icon } from "../../shared/ui/Icon/Icon";
import styles from "./DashboardPage.module.css";

export function DashboardPage() {
  const { dataset, organization } = useOutletContext<DatasetContext>();
  const [params, setParams] = useSearchParams();
  const filters = new URLSearchParams();
  if (params.get("currency")) filters.set("currency", params.get("currency")!);
  const { data, error, reload, isLoading } = useAnalytics(organization.id, dataset.id, filters.toString());
  if (!data || isLoading) return <LoadState error={error} reload={reload} />;

  const currency = data.summary.currency || "none";
  filters.set("currency", currency);
  filters.set("dataset", String(dataset.id));

  return (
    <div className="stack">
      <div className={styles.overview}>
        <h2>Показатели за весь период</h2>
        {data.currencies.length > 1 ? (
          <select aria-label="Валюта обзора" value={currency}
            onChange={event => setParams({ dataset: String(dataset.id), currency: event.target.value })}>
            {data.currencies.map(code => <option key={code || "none"} value={code || "none"}>{currencyLabel(code)}</option>)}
          </select>
        ) : <span className="tag">{currencyLabel(data.summary.currency)}</span>}
        <Link to={"/analytics?" + filters}>Выбрать период <Icon name="next" size={15} /></Link>
      </div>
      <SummaryCards summary={data.summary} />
      <div className={styles.charts}>
        <CashFlowChart data={data} />
        <CategoryChart data={data} datasetId={dataset.id} filters={filters} />
      </div>
      <RecentTransactions currency={currency} />
      <LatestModel currency={data.summary.currency} />
    </div>
  );
}

function RecentTransactions({ currency }: { currency: string }) {
  const { dataset, organization } = useOutletContext<DatasetContext>();
  const query = new URLSearchParams({ currency, sort: "newest", page_size: "5" });
  const result = useTransactions(organization.id, dataset.id, query.toString());
  if (!result.data || result.isLoading) return <LoadState error={result.error} reload={result.reload} />;
  query.delete("page_size");
  query.set("dataset", String(dataset.id));

  return (
    <section className={`panel ${styles.recent}`}>
      <header>
        <h2>Последние операции</h2>
        <Link to={"/transactions?" + query}>Все транзакции <Icon name="next" size={15} /></Link>
      </header>
      <TransactionTable organizationId={organization.id} datasetId={dataset.id} transactions={result.data.items} timeZone={organization.timezone} />
    </section>
  );
}


function LatestModel({ currency }: { currency: string | null }) {
  const { dataset, organization } = useOutletContext<DatasetContext>();
  const { history } = useExperiments(organization.id, dataset.id);
  if (!history.data) return <LoadState error={history.error} reload={history.reload} />;
  const classification = history.data.find(item =>
    item.model_type !== "linear_regression" && item.currency === currency && item.status !== "failed");
  const link = `/experiments?dataset=${dataset.id}`;
  return (
    <section className={`panel padded ${styles.model}`}>
      <div>
        <h2>{classification ? modelNames[classification.model_type] : "Анализ меток"}</h2>
        {!classification ? <p>Пока нет результатов классификации для этой валюты среди последних запусков.</p>
          : jobActive(classification) ? <p>Выполняется эксперимент № {classification.id}</p>
          : <p>
              Модель отметила {classification.metrics.flagged?.toLocaleString("ru-RU")} из {classification.prediction_rows.toLocaleString("ru-RU")} операций.
              {" "}Порог · {classification.decision_threshold.toLocaleString("ru-RU")}
            </p>}
      </div>
      <Link to={classification ? link + "&experiment=" + classification.id : link} className="secondary">
        {classification ? "Показать результат" : "К экспериментам"} <Icon name="next" size={16} />
      </Link>
    </section>
  );
}
