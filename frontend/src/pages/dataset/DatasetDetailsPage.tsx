import { Link, useNavigate, useOutletContext, useParams } from "react-router";
import type { Organization } from "../../entities/organization/organization.types";
import { importing, formatDate, formatFileSize } from "../../entities/dataset/dataset.format";
import { useCurrentOrganization } from "../../features/organization/context";
import { useDatasetDetails } from "../../features/dataset/details";
import { DatasetProfile } from "../../features/dataset/details/DatasetProfile";
import { ArchiveButton } from "../../features/dataset/details/ArchiveButton";
import { WorkerNotice } from "../../shared/ui/LoadState/WorkerNotice";
import { DatasetStatus } from "../../features/dataset/list/DatasetStatus";
import { FormError } from "../../shared/ui/FormError/FormError";
import { Icon } from "../../shared/ui/Icon/Icon";
import { LoadState } from "../../shared/ui/LoadState/LoadState";
import styles from "./DatasetPage.module.css";

export function DatasetDetailsPage() {
  const organization = useOutletContext<Organization>();
  const { role } = useCurrentOrganization();
  const { datasetId } = useParams();
  const navigate = useNavigate();
  const { data, isLoading, error, reload, process, isProcessing, processingError } =
    useDatasetDetails(organization.id, Number(datasetId));
  const back = <Link className={styles.back} to="/datasets"><Icon name="back" size={16} /> Все датасеты</Link>;

  if (isLoading || !data) return <>{back}<LoadState error={error} reload={reload} /></>;

  const { dataset, issues } = data;
  const isXML = dataset.format === "xml";
  const canProcess = role === "owner" || role === "analyst";
  const query = `?dataset=${dataset.id}`;

  return (
    <section className={styles.page}>
      {back}
      <header className="page-heading">
        <div>
          <h1>{dataset.name}</h1>
          <p>{dataset.original_filename} · {dataset.format.toUpperCase()}</p>
        </div>
        <div className="actions">
          {role === "owner" && !importing(dataset.status) && (
            <ArchiveButton dataset={dataset} onChanged={() => navigate("/datasets", { replace: true })} />
          )}
          <button type="button" className="secondary" disabled={isProcessing} onClick={reload}>
            <Icon name="refresh" size={17} />Обновить
          </button>
        </div>
      </header>
      <div className="stack">
        {importing(dataset.status) && <>
          <WorkerNotice />
          <p className="muted" role="status">Статус и число прочитанных строк обновляются автоматически. Страницу можно закрыть.</p>
        </>}
        <section className="panel padded">
          <div className="panel-heading">
            <h2>Результат импорта</h2>
            <DatasetStatus status={dataset.status} />
          </div>
          {dataset.total_rows > 0 && (
            <div className={styles.counter} aria-hidden="true">
              <span style={{ width: `${dataset.valid_rows / dataset.total_rows * 100}%` }} />
              <span style={{ width: `${dataset.invalid_rows / dataset.total_rows * 100}%` }} />
            </div>
          )}
          <dl className={styles.details}>
            <div><dt>{importing(dataset.status) ? "Прочитано строк" : "Всего строк"}</dt><dd>{dataset.total_rows.toLocaleString("ru-RU")}</dd></div>
            <div><dt>Импортировано</dt><dd>{dataset.imported_rows.toLocaleString("ru-RU")}</dd></div>
            <div><dt>С ошибками</dt><dd>{dataset.invalid_rows.toLocaleString("ru-RU")}</dd></div>
            <div><dt>Размер файла</dt><dd>{formatFileSize(dataset.file_size_bytes)}</dd></div>
            <div><dt>Загружен</dt><dd>{formatDate(dataset.created_at, organization.timezone)}</dd></div>
            <div><dt>Обработан</dt><dd>{formatDate(dataset.completed_at, organization.timezone)}</dd></div>
          </dl>
        </section>
        <FormError message={processingError || dataset.error_message || ""} />
        {dataset.status === "ready" && (
          <nav className="actions" aria-label="Операции с датасетом">
            <Link to={"/transactions" + query} className="primary"><Icon name="transactions" />Транзакции</Link>
            <Link to={"/analytics" + query} className="secondary"><Icon name="analytics" />Аналитика</Link>
            <Link to={"/experiments" + query} className="secondary"><Icon name="experiments" />Эксперименты</Link>
            {canProcess && <Link to={"/reports" + query} className="secondary"><Icon name="reports" />Отчёты</Link>}
          </nav>
        )}
        {dataset.status === "ready" && <DatasetProfile dataset={dataset} />}
        {canProcess && dataset.status === "failed" && (
          <div className="actions">
            <button type="button" className="primary" onClick={process} disabled={isProcessing}>
              {isProcessing ? "Обработка…" : "Повторить импорт"}
            </button>
          </div>
        )}
        {dataset.status === "invalid" && canProcess && (
          <Link to="/datasets">Загрузить исправленный файл</Link>
        )}
        {!!issues.length && (
          <section className="panel padded">
            <div className="panel-heading">
              <div>
                <h2>{isXML ? "Пропущенные операции" : "Пропущенные строки"}</h2>
                <p>Показано {issues.length} из {dataset.invalid_rows.toLocaleString("ru-RU")}.{" "}
                  {isXML ? "Номер означает порядковый номер операции XML, начиная с 1." : "Номера учитывают заголовок CSV."}</p>
              </div>
            </div>
            {issues.map(issue => (
              <div key={issue.row_number} className={styles.issue}>
                <strong>{isXML ? "Операция" : "Строка"} {issue.row_number}</strong>
                <span>{issue.message}</span>
              </div>
            ))}
          </section>
        )}
      </div>
    </section>
  );
}
