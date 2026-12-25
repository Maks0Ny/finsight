import { useWorkerStatus } from "../../api/worker";

export function WorkerNotice() {
  const info = useWorkerStatus();
  if (!info?.enabled || (info.worker && info.redis)) return null;
  return (
    <p className="notice" role="status">
      {info.redis
        ? "Воркер пока не отвечает. Задание сохранено и продолжится после его запуска."
        : "Нет связи с Redis. Задание сохранено в базе. Работающий воркер проверяет её каждые 15 секунд."}
    </p>
  );
}
