import { useState, type FormEvent } from "react";
import { currencyLabel } from "../../../entities/transaction/transaction.format";
import { FormError } from "../../../shared/ui/FormError/FormError";
import { Icon } from "../../../shared/ui/Icon/Icon";
import styles from "./AnalysisFilters.module.css";

type FilterProps = {
  filters: URLSearchParams;
  currencies: (string | null)[];
  currency: string | null;
  onEdit?: () => void;
  onApply: (value: URLSearchParams) => void;
};

export function AnalysisFilters({ filters, currencies, currency, onApply, onEdit }: FilterProps) {
  const [error, setError] = useState("");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const start = String(form.get("date_from"));
    const end = String(form.get("date_to"));
    if (start && end && start > end) {
      setError("Начало периода не может быть позже его окончания");
      return;
    }
    const next = new URLSearchParams();
    next.set("currency", String(form.get("currency")));
    if (start) next.set("date_from", start);
    if (end) next.set("date_to", end);
    setError("");
    onApply(next);
  }

  return (
    <form className={styles.form} onSubmit={handleSubmit} onChange={() => { setError(""); onEdit?.(); }}>
      <div className={styles.fields}>
        <label className="field">Валюта
          <select name="currency" defaultValue={currency || "none"}>
            {currencies.map(code => (
              <option key={code || "none"} value={code || "none"}>{currencyLabel(code)}</option>
            ))}
          </select>
        </label>
        <label className="field">Дата от
          <input type="date" name="date_from" defaultValue={filters.get("date_from") || ""} />
        </label>
        <label className="field">Дата до
          <input type="date" name="date_to" defaultValue={filters.get("date_to") || ""} />
        </label>
        <button className="secondary" type="submit"><Icon name="settings" size={17} />Применить</button>
        <button className="text-button" type="reset" onClick={() => {
          setError("");
          onApply(new URLSearchParams());
        }}>Сбросить</button>
      </div>
      <FormError message={error} />
    </form>
  );
}
