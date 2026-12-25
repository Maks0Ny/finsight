import { useState } from "react";
import { Link, useOutletContext } from "react-router";
import type { DatasetContext } from "../dataset/DatasetLayout";
import { currencyLabel, formatMoney } from "../../entities/transaction/transaction.format";
import { useCurrentOrganization } from "../../features/organization/context";
import { useAnalytics } from "../../features/analytics/summary";
import { AnalysisFilters } from "../../features/analytics/summary/AnalysisFilters";
import { useExportReport, type ReportType } from "../../features/reports/export";
import { ReportHistory } from "../../features/reports/export/ReportHistory";
import { Icon } from "../../shared/ui/Icon/Icon";
import { LoadState } from "../../shared/ui/LoadState/LoadState";
import { FormError } from "../../shared/ui/FormError/FormError";
import styles from "./ReportsPage.module.css";

export function ReportsPage() {
  const { role, membersLoading, membersError, reloadMembers } = useCurrentOrganization();
  if (membersLoading || membersError) return <LoadState error={membersError} reload={reloadMembers} />;
  if (role !== "owner" && role !== "analyst") {
    return (
      <section className="panel empty-state">
        <Icon name="reports" size={36} />
        <h2>Доступен только просмотр</h2>
        <p>Скачивать отчёты могут владелец и аналитики организации.</p>
        <Link to="/analytics" className="secondary">Открыть аналитику</Link>
      </section>
    );
  }
  return <ReportBuilder />;
}

function ReportBuilder() {
  const { dataset, organization } = useOutletContext<DatasetContext>();
  const [filters, setFilters] = useState(new URLSearchParams());
  const [edited, setEdited] = useState(false);
  const [type, setType] = useState<ReportType>("transactions");
  const { data, isLoading, error, reload } = useAnalytics(organization.id, dataset.id, filters.toString());
  const report = useExportReport(organization.id, dataset.id);

  if (isLoading || !data) return <LoadState error={error} reload={reload} />;
  const { summary, currencies } = data;
  const query = new URLSearchParams(filters);
  query.set("currency", summary.currency || "none");
  const transactionsQuery = new URLSearchParams(query);
  transactionsQuery.set("dataset", String(dataset.id));

  return (
    <div className="stack">
      <section className="panel padded">
        <div className="panel-heading">
          <div><h2>Отчёт по датасету</h2><p>Выберите валюту и период, затем примените условия к выборке.</p></div>
        </div>
        <AnalysisFilters filters={filters} currency={summary.currency} currencies={currencies}
          onEdit={() => setEdited(true)}
          onApply={next => { setFilters(next); setEdited(false); }} />
      </section>
      {edited && <p className="notice" role="status">Примените новые условия, чтобы обновить выборку и скачать отчёт.</p>}
      <section className="panel padded" hidden={edited}>
        <div className="panel-heading">
          <div>
            <h2>Содержимое CSV</h2>
            <p>Валюта · {currencyLabel(summary.currency)}. Операций в выборке · {summary.total.toLocaleString("ru-RU")}</p>
          </div>
        </div>
        <div className={styles.options}>
          <label>
            <input name="report" type="radio" checked={type === "transactions"} onChange={() => setType("transactions")} />
            <span><strong>Все операции</strong>Дата, описание, категория, сумма и метка из выписки.</span>
          </label>
          <label>
            <input name="report" type="radio" checked={type === "categories"} onChange={() => setType("categories")} />
            <span><strong>Сводка по категориям</strong>Количество операций, поступления, расходы и оборот.</span>
          </label>
        </div>
        {summary.total ? (
          <p className="muted">
            Поступления · {formatMoney(summary.income, summary.currency)}. Расходы · {formatMoney(summary.expense, summary.currency)}.
          </p>
        ) : <p className="notice">Нет операций за выбранный период.</p>}

        <div className={styles.actions}>
          <button type="button" className="primary" disabled={report.isLoading || !summary.total}
            onClick={() => report.download(type, query)}>
            <Icon name="download" size={18} />{report.isLoading ? "Готовим файл…" : "Скачать CSV"}
          </button>
          <Link to={"/transactions?" + transactionsQuery}>Проверить выборку</Link>
        </div>
      </section>
      {report.message && <p className="notice" role="status">{report.message}</p>}
      <FormError message={report.error} />
      <ReportHistory organizationId={organization.id} datasetId={dataset.id} timeZone={organization.timezone}
        jobId={report.jobId} busy={report.isLoading} onDownload={report.download} />
    </div>
  );
}
