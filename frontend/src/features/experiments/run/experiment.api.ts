import { httpClient } from "../../../shared/api/httpClient";
import { ApiError } from "../../../shared/api/ApiError";
import type { CurrencySample } from "../../../entities/dataset/dataset.types";
import type { Experiment, ExperimentRequest, PredictionPage } from "../../../entities/experiment/experiment.types";

function path(organizationId: number, datasetId: number) {
  return `/organizations/${organizationId}/datasets/${datasetId}/experiments`;
}

export async function getExperiments(organizationId: number, datasetId: number, signal: AbortSignal, id?: number) {
  const url = path(organizationId, datasetId);
  const recent = await httpClient<Experiment[]>(url, { signal });
  // Сохранённая ссылка может указывать на запуск старше последних двадцати.
  if (id && !recent.some(item => item.id === id)) {
    try {
      recent.push(await httpClient<Experiment>(url + "/" + id, { signal }));
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) throw error;
    }
  }
  return recent;
}

export function startExperiment(organizationId: number, datasetId: number, data: ExperimentRequest) {
  return httpClient<Experiment>(path(organizationId, datasetId), { method: "POST", body: JSON.stringify(data) });
}

export function applyExperiment(organizationId: number, experiment: Experiment, targetId: number) {
  return httpClient<Experiment>(
    `${path(organizationId, experiment.dataset_id)}/${experiment.id}/apply`,
    { method: "POST", body: JSON.stringify({ dataset_id: targetId }) },
  );
}

export function getPredictions(organizationId: number, datasetId: number, id: number, query: string, signal: AbortSignal) {
  return httpClient<PredictionPage>(
    `${path(organizationId, datasetId)}/${id}/predictions?${query}`, { signal },
  );
}

export function getExperimentOptions(org: number, dataset: number, signal: AbortSignal) {
  return httpClient<CurrencySample[]>(`${path(org, dataset)}/options`, { signal });
}
