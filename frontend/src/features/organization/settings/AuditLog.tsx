import { useCallback } from "react";
import type { Organization } from "../../../entities/organization/organization.types";
import { formatDate } from "../../../entities/dataset/dataset.format";
import { useRequest } from "../../../shared/api/useRequest";
import { Icon } from "../../../shared/ui/Icon/Icon";
import { LoadState } from "../../../shared/ui/LoadState/LoadState";
import { getEvents } from "./settings.api";

const actions: Record<string, string> = {
  "organization.created": "Организация создана",
  "organization.updated": "Параметры изменены",
  "member.added": "Добавлен участник",
  "member.removed": "Исключён участник",
  "member.viewer": "Назначен наблюдатель",
  "member.analyst": "Назначен аналитик",
  "dataset.uploaded": "Загружен файл",
  "dataset.archived": "Датасет в архиве",
  "dataset.restored": "Датасет восстановлен",
  "import.requested": "Запрошен импорт",
  "import.invalid": "Отклонён файл",
  "import.failed": "Ошибка импорта",
  "import.ready": "Завершён импорт",
  "experiment.requested": "Запущен эксперимент",
  "experiment.succeeded": "Завершён эксперимент",
  "experiment.failed": "Ошибка эксперимента",
  "report.requested": "Запрошен отчёт",
  "report.succeeded": "Создан отчёт",
  "report.failed": "Ошибка отчёта",
  "report.download": "Выдан отчёт",
};

export function AuditLog({ organization }: { organization: Organization }) {
  const load = useCallback((signal: AbortSignal) => getEvents(organization.id, signal), [organization]);
  const { data, error, reload } = useRequest(load);
  return (
    <section className="panel padded">
      <header className="panel-heading">
        <div><h2>Журнал действий</h2><p>Последние 30 событий организации</p></div>
        <button type="button" onClick={reload} className="icon-button" aria-label="Обновить журнал"><Icon name="refresh" /></button>
      </header>
      {!data ? <LoadState error={error} reload={reload} /> : !data.length ? <p className="muted">Событий пока нет.</p> :
        <div className="table-wrapper">
          <table className="data-table compact-table">
            <thead><tr><th>Действие</th><th>ID объекта</th><th>ID участника</th><th>Дата и время</th></tr></thead>
            <tbody>{data.map(event => (
              <tr key={event.id}>
                <td data-label="Действие">{actions[event.action] || event.action}</td>
                <td data-label="ID объекта">{event.resource_id}</td>
                <td data-label="ID участника">{event.actor_user_id}</td>
                <td data-label="Время">{formatDate(event.created_at, organization.timezone)}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>}
    </section>
  );
}
