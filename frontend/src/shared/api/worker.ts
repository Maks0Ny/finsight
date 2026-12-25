import { httpClient } from "./httpClient";
import { useRequest } from "./useRequest";

export type JobStatus = "pending" | "running" | "succeeded" | "failed";
export const jobLabels: Record<JobStatus, string> = {
  pending: "В очереди", running: "Обработка", succeeded: "Готово", failed: "Ошибка",
};

export function jobActive(job: { status: JobStatus }) {
  return job.status === "pending" || job.status === "running";
}

type WorkerStatus = {
  enabled: boolean;
  redis: boolean;
  worker: boolean;
  queued: number | null;
  max_csv_mb: number;
};

export function getWorkerStatus(signal: AbortSignal) {
  return httpClient<WorkerStatus>("/health/worker", { signal });
}

function offline(data: WorkerStatus) {
  return data.enabled && (!data.worker || !data.redis);
}

export function useWorkerStatus() {
  return useRequest(getWorkerStatus, offline).data;
}
