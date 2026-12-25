import { useState, type FormEvent } from "react";
import type { Organization } from "../../../entities/organization/organization.types";
import { getRequestError } from "../../../shared/api/useRequest";
import { FormError } from "../../../shared/ui/FormError/FormError";
import { useCurrentOrganization } from "../context";
import { saveOrganization } from "./settings.api";

export function OrganizationForm({ organization }: { organization: Organization }) {
  const { updateOrganization } = useCurrentOrganization();
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const name = String(form.get("name")).trim();
    const base_currency = String(form.get("base_currency")).trim().toUpperCase();
    const timezone = String(form.get("timezone")).trim();
    setSaved(false);
    if (!name || !timezone) return setError("Укажите название и часовой пояс");
    setBusy(true);
    setError("");
    try {
      const result = await saveOrganization(organization.id, { name, base_currency, timezone });
      updateOrganization(result);
      setSaved(true);
    } catch (reason) {
      setError(getRequestError(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="stack" onSubmit={submit} onChange={() => setSaved(false)}>
      <div className="form-fields">
        <label className="field">Название
          <input name="name" defaultValue={organization.name} maxLength={200} required />
        </label>
        <label className="field">Базовая валюта
          <input name="base_currency" defaultValue={organization.base_currency} maxLength={3}
            pattern="[A-Za-z]{3}" title="Три латинские буквы" required />
        </label>
        <label className="field">Часовой пояс
          <input name="timezone" defaultValue={organization.timezone} maxLength={64} required list="timezones" />
          <datalist id="timezones">
            {["Europe/Moscow", "Asia/Yekaterinburg", "Asia/Novosibirsk", "Asia/Vladivostok", "UTC"].map(zone =>
              <option key={zone}>{zone}</option>)}
          </datalist>
        </label>
      </div>
      <FormError message={error} />
      <div className="actions">
        <button type="submit" className="primary" disabled={busy}>Сохранить организацию</button>
        {saved && <span role="status" className="positive">Изменения сохранены</span>}
      </div>
    </form>
  );
}
