import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import type { Experiment } from "../../../entities/experiment/experiment.types";
import type { Dataset } from "../../../entities/dataset/dataset.types";
import { getRequestError } from "../../../shared/api/useRequest";
import { FormError } from "../../../shared/ui/FormError/FormError";
import { applyExperiment } from "./experiment.api";

type Props = {
  organizationId: number;
  experiment: Experiment;
  datasets: Dataset[];
  onApplied: (result: Experiment) => void;
};

export function ApplyExperiment({ organizationId, experiment, datasets, onApplied }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const targets = datasets.filter(item => item.id !== experiment.dataset_id);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const id = Number(new FormData(event.currentTarget).get("target"));
    setBusy(true);
    setError("");
    try {
      onApplied(await applyExperiment(organizationId, experiment, id));
    } catch (reason) {
      setError(getRequestError(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel padded">
      <header className="panel-heading">
        <div>
          <h2>Проверить на другом файле</h2>
          <p>Примените модель № {experiment.id} без повторного обучения. Результат сохранится в выбранном датасете.</p>
        </div>
      </header>
      {targets.length ? <form onSubmit={submit} className="actions">
        <select aria-label="Датасет для проверки" name="target" required defaultValue="" disabled={busy}>
          <option value="" disabled>Выберите датасет</option>
          {targets.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}
        </select>
        <button type="submit" className="secondary" disabled={busy}>Применить модель</button>
        <FormError message={error} />
      </form> : <Link to="/datasets">Загрузить ещё один файл</Link>}
    </section>
  );
}
