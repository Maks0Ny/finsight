import { useCallback } from "react";
import { formatFileSize, formatDate } from "../../../entities/dataset/dataset.format";
import { useRequest } from "../../../shared/api/useRequest";
import { jobActive, jobLabels } from "../../../shared/api/worker";
import { LoadState } from "../../../shared/ui/LoadState/LoadState";
import { WorkerNotice } from "../../../shared/ui/LoadState/WorkerNotice";
import { Icon } from "../../../shared/ui/Icon/Icon";
import { getReports, reportNames, type Report } from "./report.api";

type Props = {
  organizationId: number;
  datasetId: number;
  timeZone: string;
  jobId: number;
  busy: boolean;
  onDownload: (id: number) => void;
};

function preparing(reports: Report[]) {
  return reports.some(jobActive);
}

export function ReportHistory({ organizationId, datasetId, timeZone, jobId, busy, onDownload }: Props) {
  const load = useCallback((signal: AbortSignal) =>
    getReports(organizationId, datasetId, signal), [organizationId, datasetId, jobId]);
  const { data, error, reload } = useRequest(load, preparing);
  if (!data) return <LoadState error={error} reload={reload} />;

  return (
    <section className="panel padded">
      <header className="panel-heading">
        <div><h2>История отчётов</h2><p>Последние 20 выгрузок по этому датасету</p></div>
        <button type="button" className="icon-button" onClick={reload} aria-label="Обновить отчёты"><Icon name="refresh" /></button>
      </header>
      {preparing(data) && <WorkerNotice />}
      {!data.length ? <p className="muted">Здесь появятся готовые файлы и статус обработки.</p> :
        <div className="table-wrapper">
          <table className="data-table compact-table">
            <thead><tr><th>Отчёт</th><th>Создан</th><th>Состояние</th><th>Файл</th></tr></thead>
            <tbody>{data.map(item => (
              <tr key={item.id}>
                <td data-label="Отчёт">№ {item.id} · {reportNames[item.report_type]}
                  {item.filters.experiment_id && ` · эксперимент № ${item.filters.experiment_id}`}
                </td>
                <td data-label="Создан">{formatDate(item.created_at, timeZone)}</td>
                <td data-label="Состояние"><span className={`tag ${jobActive(item) ? "pending" : item.status === "failed" ? "negative" : "positive"}`}>
                  {jobLabels[item.status]}
                </span></td>
                <td data-label="Файл">{item.status === "succeeded"
                  ? <button className="text-button" type="button" disabled={busy} onClick={() => onDownload(item.id)}>
                      <Icon name="download" size={16} /> Скачать · {formatFileSize(item.file_size_bytes)}
                    </button>
                  : item.error_message || "—"}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>}
    </section>
  );
}
