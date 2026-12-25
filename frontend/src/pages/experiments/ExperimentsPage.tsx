import { Fragment, useCallback } from "react";
import { Link, useOutletContext, useSearchParams } from "react-router";
import type { DatasetContext } from "../dataset/DatasetLayout";
import { modelNames, type Experiment, type ExperimentRequest } from "../../entities/experiment/experiment.types";
import { formatDate } from "../../entities/dataset/dataset.format";
import { currencyLabel } from "../../entities/transaction/transaction.format";
import { getExperimentOptions } from "../../features/experiments/run/experiment.api";
import { useCurrentOrganization } from "../../features/organization/context";
import { ExperimentForm, useExperiments } from "../../features/experiments/run";
import { ApplyExperiment } from "../../features/experiments/run/ApplyExperiment";
import { ExperimentMetrics } from "../../features/experiments/run/ExperimentMetrics";
import { Predictions } from "../../features/experiments/run/Predictions";
import { useRequest } from "../../shared/api/useRequest";
import { jobActive, jobLabels } from "../../shared/api/worker";
import { LoadState } from "../../shared/ui/LoadState/LoadState";
import { WorkerNotice } from "../../shared/ui/LoadState/WorkerNotice";
import { Icon } from "../../shared/ui/Icon/Icon";

export function ExperimentsPage() {
  const { dataset, organization, ready } = useOutletContext<DatasetContext>();
  const { role, membersLoading, membersError, reloadMembers } = useCurrentOrganization();
  const [params, setParams] = useSearchParams();
  const selectedId = Number(params.get("experiment"));
  const { history, run, isRunning, runError } = useExperiments(organization.id, dataset.id, selectedId);
  const load = useCallback((signal: AbortSignal) =>
    getExperimentOptions(organization.id, dataset.id, signal), [organization.id, dataset.id]);
  const profiles = useRequest(load);
  const experiments = history.data ?? [];
  const selected = params.has("experiment") ? experiments.find(item => item.id === selectedId) : experiments[0];
  const canRun = role === "owner" || role === "analyst";

  function showExperiment(result: Experiment) {
    setParams({ dataset: String(result.dataset_id), experiment: String(result.id) });
  }

  async function handleRun(data: ExperimentRequest) {
    const result = await run(data);
    if (result) showExperiment(result);
  }

  return (
    <div className="stack">
      {membersLoading || membersError ? (
        <LoadState error={membersError} reload={reloadMembers} message="Проверяем права…" />
      ) : canRun ? (
        profiles.data?.length ? (
          <ExperimentForm profiles={profiles.data} isRunning={isRunning} error={runError} onRun={handleRun} />
        ) : <LoadState error={profiles.error} reload={profiles.reload} />
      ) : <p className="notice">Запуск экспериментов доступен владельцу и аналитикам.</p>}
      {history.error || history.isLoading ? (
        <LoadState error={history.error} reload={history.reload} message="Загружаем результаты…" />
      ) : !selected && params.has("experiment") ? (
        <section className="panel empty-state">
          <h2>Такого эксперимента нет в этом датасете</h2>
          <Link className="secondary" to={`/experiments?dataset=${dataset.id}`}>К последним запускам</Link>
        </section>
      ) : !selected ? (
        <section className="panel empty-state">
          <Icon name="experiments" size={38} />
          <h2>Экспериментов пока нет</h2>
          <p>После запуска здесь появятся метрики модели и прогнозы по операциям.</p>
        </section>
      ) : (
        <>
          <section className="panel padded">
            <div className="panel-heading">
              <div>
                <h2>{modelNames[selected.model_type]} · № {selected.id}</h2>
                <p>{formatDate(selected.created_at, organization.timezone)} · {currencyLabel(selected.currency)}
                  {selected.hyperparameters.source_experiment_id && <>
                    {" · Применена "}
                    <Link to={`/experiments?dataset=${selected.hyperparameters.source_dataset_id}&experiment=${selected.hyperparameters.source_experiment_id}`}>
                      модель № {selected.hyperparameters.source_experiment_id}
                    </Link>
                    {" без переобучения"}
                  </>}
                </p>
              </div>
              <select aria-label="История запусков" value={selected.id}
                onChange={event => showExperiment(experiments[event.target.selectedIndex])}>
                {experiments.map(item => (
                  <option value={item.id} key={item.id}>
                    № {item.id} · {modelNames[item.model_type]} · {jobLabels[item.status]}
                  </option>
                ))}
              </select>
            </div>
            {jobActive(selected) ? <div className="stack">
              <WorkerNotice />
              <p className="notice" role="status">
                {jobLabels[selected.status]} · Сохранено прогнозов {selected.prediction_rows.toLocaleString("ru-RU")}.
                {" "}Результат появится автоматически. Можете перейти на другую страницу.
              </p>
            </div> : selected.status === "failed" ?
              <p role="alert" className="form-error">{selected.error_message || "Не удалось выполнить эксперимент"}</p> :
              <ExperimentMetrics experiment={selected} />}
          </section>
          {selected.status === "succeeded" && (selected.prediction_rows > 0 ? <Fragment key={selected.id}>
            <Predictions experiment={selected} organizationId={organization.id} canExport={canRun} />
            {canRun && !selected.hyperparameters.source_experiment_id &&
              <ApplyExperiment organizationId={organization.id} experiment={selected}
                datasets={ready} onApplied={showExperiment} />}
          </Fragment> : <p className="notice">У этого запуска сохранились только метрики. Для построчных прогнозов запустите модель заново.</p>)}
        </>
      )}
    </div>
  );
}
