import { httpClient } from "../../../shared/api/httpClient";
import type { JobStatus } from "../../../shared/api/worker";

export type ReportType = "transactions" | "categories" | "predictions";
export type Report = {
  id: number;
  report_type: ReportType;
  status: JobStatus;
  error_message: string | null;
  filters: { experiment_id?: number; filters?: Record<string, string>; prediction_filters?: Record<string, string> };
  created_at: string;
  file_size_bytes: number;
};

export const reportNames = {
  transactions: "Транзакции", categories: "Сводка по категориям", predictions: "Прогнозы",
};

function path(organizationId: number, datasetId: number) {
  return `/organizations/${organizationId}/datasets/${datasetId}/reports`;
}

export function requestReport(
  organizationId: number, datasetId: number, type: ReportType, filters: URLSearchParams,
  signal: AbortSignal, experimentId?: number,
) {
  const values = Object.fromEntries(filters);
  // Выгрузке нужны все совпадения, включая строки за пределами текущей страницы.
  delete values.page;
  delete values.page_size;
  const body = type === "predictions"
    ? { report_type: type, experiment_id: experimentId, prediction_filters: values }
    : { report_type: type, filters: values };
  return httpClient<Report>(path(organizationId, datasetId), { method: "POST", signal, body: JSON.stringify(body) });
}

export function getReports(org: number, dataset: number, signal: AbortSignal) {
  return httpClient<Report[]>(path(org, dataset), { signal });
}

export function getReport(org: number, dataset: number, id: number, signal: AbortSignal) {
  return httpClient<Report>(`${path(org, dataset)}/${id}`, { signal });
}

export function downloadReport(org: number, dataset: number, id: number, signal: AbortSignal) {
  return httpClient<Blob>(`${path(org, dataset)}/${id}/download`, { signal }, "blob");
}
