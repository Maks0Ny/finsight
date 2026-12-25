import { useEffect, useRef, useState } from "react";
import { getRequestError } from "../../../shared/api/useRequest";
import { jobActive } from "../../../shared/api/worker";
import { downloadReport, getReport, requestReport, type ReportType } from "./report.api";

export function useExportReport(organizationId: number, datasetId: number) {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [jobId, setJobId] = useState(0);
  const pending = useRef<AbortController | null>(null);

  // На другом экране не скачиваем файл автоматически. Он останется в истории.
  useEffect(() => () => pending.current?.abort(), [organizationId, datasetId]);

  async function download(typeOrId: ReportType | number, filters = new URLSearchParams(), experimentId?: number) {
    if (pending.current) return;
    const request = new AbortController();
    const { signal } = request;
    pending.current = request;
    setIsLoading(true);
    setError("");
    setMessage("");
    try {
      let id: number;
      if (typeof typeOrId === "number") {
        id = typeOrId;
      } else {
        let job = await requestReport(organizationId, datasetId, typeOrId, filters, signal, experimentId);
        if (signal.aborted) return;
        id = job.id;
        setJobId(id);
        setMessage(`Готовим отчёт № ${id}. Его можно будет повторно скачать в разделе «Отчёты».`);
        const deadline = Date.now() + 60000;
        while (jobActive(job) && Date.now() < deadline) {
          await new Promise(resolve => window.setTimeout(resolve, 1500));
          if (signal.aborted) return;
          job = await getReport(organizationId, datasetId, id, signal);
        }
        if (jobActive(job)) {
          setMessage(`Отчёт № ${id} ещё готовится. Когда обработка закончится, скачайте его из истории отчётов.`);
          return;
        }
        setMessage("");
        if (job.status === "failed") {
          setError(job.error_message || "Не удалось создать отчёт");
          return;
        }
      }
      const file = await downloadReport(organizationId, datasetId, id, signal);
      if (signal.aborted) return;
      const url = URL.createObjectURL(file);
      const link = document.createElement("a");
      link.href = url;
      link.download = `finsight-${datasetId}-${id}.csv`;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (reason) {
      if (!signal.aborted) {
        setMessage("");
        setError(getRequestError(reason));
      }
    } finally {
      pending.current = null;
      if (!signal.aborted) setIsLoading(false);
    }
  }

  return { download, isLoading, error, jobId, message };
}
