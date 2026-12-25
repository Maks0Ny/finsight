import { useEffect, useState } from "react";
import { Link, Outlet, useLocation, useOutletContext, useSearchParams } from "react-router";
import type { Dataset } from "../../entities/dataset/dataset.types";
import type { Organization } from "../../entities/organization/organization.types";
import { useCurrentOrganization } from "../../features/organization/context";
import { useDatasetList } from "../../features/dataset/list";
import { DatasetStatus } from "../../features/dataset/list/DatasetStatus";
import { mainNavigation } from "../app/components/sidebar/sidebarNavigation";
import { Icon } from "../../shared/ui/Icon/Icon";
import { LoadState } from "../../shared/ui/LoadState/LoadState";
import styles from "./DatasetLayout.module.css";

export type DatasetContext = { organization: Organization; dataset: Dataset; ready: Dataset[] };

export function DatasetLayout() {
  const organization = useOutletContext<Organization>();
  const { role } = useCurrentOrganization();
  const { datasets, isLoading, error, reload } = useDatasetList(organization.id);
  const { pathname } = useLocation();
  const [params, setParams] = useSearchParams();
  const requestedId = Number(params.get("dataset"));
  const [lastId, setLastId] = useState(requestedId);
  const ready = datasets.filter(item => item.status === "ready");
  const dataset = params.has("dataset")
    ? ready.find(item => item.id === requestedId)
    : ready.find(item => item.id === lastId) ?? ready[0];
  const heading = mainNavigation.find(item => item.path === pathname)?.label;
  const canUpload = role === "owner" || role === "analyst";

  useEffect(() => {
    if (!dataset) return;
    setLastId(dataset.id);
    // Сохраняем выбранный файл в ссылке при переходе через боковое меню.
    if (!params.has("dataset")) {
      const next = new URLSearchParams(params);
      next.set("dataset", String(dataset.id));
      setParams(next, { replace: true });
    }
  }, [dataset, params, setParams]);

  return (
    <section>
      <header className="page-heading">
        <div>
          <h1>{heading}</h1>
          {dataset && (
            <p>
              <Link to={`/datasets/${dataset.id}`}>О датасете</Link>
              {" · Операций — "}{dataset.imported_rows.toLocaleString("ru-RU")}
            </p>
          )}
        </div>
        <div className={styles.actions}>
          {ready.length > 0 && (
            <label className={styles.selector}>
              <Icon name="datasets" size={17} />
              <select aria-label="Датасет" value={dataset?.id ?? ""} title={dataset?.name}
                onChange={event => setParams({ dataset: event.target.value })}>
                {!dataset && <option value="" disabled>Выберите датасет</option>}
                {ready.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select>
            </label>
          )}
          {pathname === "/dashboard" && dataset && canUpload && (
            <Link to="/datasets" className="primary"><Icon name="upload" size={18} />Загрузить файл</Link>
          )}
        </div>
      </header>

      {isLoading || error ? (
        <LoadState error={error} reload={reload} message="Загружаем датасеты…" />
      ) : !dataset && params.has("dataset") ? (
        <div className="panel empty-state">
          <p>Выбранный датасет недоступен. Выберите другой файл в этой организации.</p>
          <Link className="secondary" to="/datasets">Все датасеты</Link>
        </div>
      ) : !dataset ? (
        <div className="stack">
          <section className="panel empty-state">
            <Icon name="datasets" size={42} />
            <h2>{datasets.length ? "Пока нет готовых датасетов" : "Здесь появятся данные организации"}</h2>
            <p>{canUpload
              ? "Загрузите выписку в CSV или XML либо воспользуйтесь примером, чтобы посмотреть транзакции и аналитику."
              : "После импорта файла владельцем или аналитиком здесь появятся операции."}</p>
            <div className="actions">
              <Link to="/datasets" className="primary">
                <Icon name={canUpload ? "upload" : "datasets"} size={18} />
                {canUpload ? "Загрузить файл" : "К датасетам"}
              </Link>
              {canUpload && <a className="secondary" href="/finsight-example.csv" download>Пример CSV</a>}
            </div>
          </section>
          {!!datasets.length && (
            <section className="panel padded">
              <div className="panel-heading"><h2>Последние файлы</h2><Link to="/datasets">Все датасеты</Link></div>
              {datasets.slice(0, 5).map(item => (
                <Link className={styles.recent} key={item.id} to={`/datasets/${item.id}`}>
                  <span>{item.name}</span><DatasetStatus status={item.status} />
                </Link>
              ))}
            </section>
          )}
        </div>
      ) : (
        <div className="stack">
          {dataset.adapter_name === "fraud_transactions" && (
            <p className="notice">В этом CSV указаны суммы покупок. Знак «+» отражает исходную запись, поступления на счёт по нему определить нельзя.</p>
          )}
          <Outlet key={dataset.id} context={{ organization, dataset, ready }} />
        </div>
      )}
    </section>
  );
}
