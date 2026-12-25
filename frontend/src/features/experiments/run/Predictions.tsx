import { useCallback, useState, type FormEvent } from "react";
import { Link } from "react-router";
import type { Experiment } from "../../../entities/experiment/experiment.types";
import { formatMoney } from "../../../entities/transaction/transaction.format";
import { useRequest } from "../../../shared/api/useRequest";
import { LoadState } from "../../../shared/ui/LoadState/LoadState";
import { Pagination } from "../../../shared/ui/Pagination/Pagination";
import { Icon } from "../../../shared/ui/Icon/Icon";
import { FormError } from "../../../shared/ui/FormError/FormError";
import { useExportReport } from "../../reports/export";
import { getPredictions } from "./experiment.api";
import { percent } from "./ExperimentMetrics";
import styles from "./Predictions.module.css";

const sampleNames = { train: "Обучение", test: "Проверка", inference: "Вне выборки" };

type Props = { organizationId: number; experiment: Experiment; canExport: boolean };

export function Predictions({ organizationId, experiment, canExport }: Props) {
  const { dataset_id, id, model_type, currency } = experiment;
  const linear = model_type === "linear_regression";
  const [filters, setFilters] = useState(new URLSearchParams());
  const [edited, setEdited] = useState(false);
  const [page, setPage] = useState(1);
  const report = useExportReport(organizationId, dataset_id);
  const load = useCallback((signal: AbortSignal) => {
    const query = new URLSearchParams(filters);
    query.set("page", String(page));
    query.set("page_size", "10");
    return getPredictions(organizationId, dataset_id, id, query.toString(), signal);
  }, [organizationId, dataset_id, id, filters, page]);
  const { data, isLoading, error, reload } = useRequest(load);

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = new URLSearchParams();
    new FormData(event.currentTarget).forEach((value, name) => {
      if (value) next.set(name, String(value));
    });
    setFilters(next);
    setEdited(false);
    setPage(1);
  }

  return (
    <section className={`panel ${styles.results}`}>
      <header className="panel-heading">
        <div>
          <h2>{linear ? "Отклонения сумм" : "Прогнозы по операциям"}</h2>
          <p>{linear ? "Сначала наибольшие отклонения по модулю. Разница равна факту минус оценка модели."
            : "Сначала высокие оценки класса 1. Исходная метка взята из файла."}</p>
        </div>
        {canExport && (
          <button type="button" className="secondary" disabled={edited || isLoading || !data?.total || report.isLoading}
            onClick={() => report.download("predictions", filters, id)}>
            <Icon name="download" size={17} />{report.isLoading ? "Подготовка…" : "Скачать прогнозы"}
          </button>
        )}
      </header>
      <form className={styles.filters} onSubmit={apply} onChange={() => setEdited(true)}>
        <label className="field">Выборка
          <select name="sample">
            <option value="">Все строки</option>
            {!experiment.hyperparameters.source_experiment_id && <option value="train">Обучение</option>}
            <option value="test">Проверка</option>
            <option value="inference">Вне выборки</option>
          </select>
        </label>
        {!linear && <>
          <label className="field">Прогноз класса
            <select name="predicted_label">
              <option value="">Все классы</option><option value="1">Только 1</option><option value="0">Только 0</option>
            </select>
          </label>
          <label className="field">Оценка от
            <input type="number" step="0.001" min="0" max="1" name="min_risk" placeholder="0 – 1" />
          </label>
        </>}
        <button type="submit" className="primary">Применить</button>
        <button type="reset" className="text-button" onClick={() => {
          setFilters(new URLSearchParams()); setEdited(false); setPage(1);
        }}>Сбросить</button>
      </form>
      {report.message && <p className="notice" role="status">{report.message}</p>}
      <FormError message={report.error} />
      {edited && <p className="notice">Примените фильтры для обновления прогнозов и выгрузки.</p>}
      {!data || isLoading ? <LoadState error={error} reload={reload} message="Загружаем прогнозы…" /> :
        !data.total ? <p className="empty-state">По выбранным условиям нет прогнозов.</p> :
        <>
          <p className={styles.count}>Операций · {data.total.toLocaleString("ru-RU")}
            {data.flagged !== null && ` · Прогноз класса 1 у ${data.flagged.toLocaleString("ru-RU")}`}
          </p>
          <div className="table-wrapper">
            <table className="data-table compact-table">
              <thead>
                <tr>
                  <th>Операция</th><th>Выборка</th><th className="numeric">Сумма</th>
                  <th className="numeric">{linear ? "Оценка" : "Метка файла"}</th>
                  <th className="numeric">{linear ? "Разница" : "Прогноз"}</th><th>Объяснение</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map(item => {
                  const row = item.transaction;
                  return (
                    <tr key={row.id}>
                      <td data-label="№ в файле">
                        <Link to={`/transactions?dataset=${dataset_id}&row_number=${row.source_row_number}`}>
                          № {row.source_row_number} · {row.description || row.category || "Операция"}
                        </Link>
                      </td>
                      <td data-label="Выборка">{sampleNames[item.sample]}</td>
                      <td className="numeric" data-label="Сумма">{formatMoney(row.amount, currency)}</td>
                      <td className="numeric" data-label={linear ? "Оценка" : "Метка файла"}>
                        {linear ? formatMoney(item.predicted_amount, currency) : row.source_label ?? "—"}
                      </td>
                      <td className="numeric" data-label={linear ? "Разница" : "Прогноз"}>
                        {linear ? formatMoney(item.difference, currency) :
                          <span className={item.predicted_label ? "tag pending" : "tag"}>
                            {item.predicted_label} · {percent(item.probability)}
                          </span>}
                      </td>
                      <td data-label="Объяснение">
                        <details>
                          <summary>Почему</summary>
                          {item.explanation.map((reason, i) => <p key={i}>{reason}</p>)}
                          {model_type === "logistic_regression" && <p>Показаны вклады до применения сигмоиды.</p>}
                        </details>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <Pagination page={page} pageSize={data.page_size} total={data.total} onChange={setPage} />
        </>}
    </section>
  );
}
