import { useState } from "react";
import type { Dataset } from "../../../entities/dataset/dataset.types";
import { getRequestError } from "../../../shared/api/useRequest";
import { FormError } from "../../../shared/ui/FormError/FormError";
import { setArchived } from "./datasetDetails.api";

type Props = { dataset: Dataset; onChanged: () => void };

export function ArchiveButton({ dataset, onChanged }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function change() {
    const archive = !dataset.archived_at;
    if (archive && !window.confirm("Убрать датасет из общей работы? Владелец сможет вернуть его из архива.")) return;
    setError("");
    setBusy(true);
    try {
      await setArchived(dataset.organization_id, dataset.id, archive);
      onChanged();
    } catch (reason) {
      setError(getRequestError(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <button className="text-button" type="button" disabled={busy} onClick={change}>
        {dataset.archived_at ? "Восстановить" : "В архив"}
      </button>
      <FormError message={error} />
    </div>
  );
}
