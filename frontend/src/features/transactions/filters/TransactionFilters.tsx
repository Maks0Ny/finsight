import { type FormEvent, useState } from "react";
import { currencyLabel } from "../../../entities/transaction/transaction.format";
import { FormError } from "../../../shared/ui/FormError/FormError";
import { Icon } from "../../../shared/ui/Icon/Icon";
import styles from "./TransactionFilters.module.css";

type FilterProps = {
  filters: URLSearchParams;
  categories: string[];
  currencies: (string | null)[];
  onEdit: () => void;
  onApply: (params: URLSearchParams) => void;
};

export function TransactionFilters({ filters, categories, currencies, onApply, onEdit }: FilterProps) {
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState(
    ["date_from", "date_to", "source_label", "direction", "row_number", "amount_min", "amount_max"].some(key => filters.has(key)),
  );

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const params = new URLSearchParams();
    new FormData(event.currentTarget).forEach((value, name) => {
      const text = String(value).trim();
      if (text) params.set(name, text);
    });
    if (params.get("date_from") && params.get("date_to") && params.get("date_from")! > params.get("date_to")!) {
      setError("Начало периода не может быть позже его окончания");
      return;
    }
    if (params.has("amount_min") && params.has("amount_max") &&
      Number(params.get("amount_min")) > Number(params.get("amount_max"))) {
      setError("Сумма «от» не может превышать сумму «до»");
      return;
    }
    setError("");
    onApply(params);
  }

  return (
    <form className={styles.form} onSubmit={handleSubmit} onChange={() => { setError(""); onEdit(); }}>
      <div className={styles.filters}>
        <input type="search" name="q" maxLength={150} defaultValue={filters.get("q") || ""}
          placeholder="Описание, категория или ID" aria-label="Поиск транзакции" />
        <select name="category" aria-label="Категория" defaultValue={filters.get("category") || ""}>
          <option value="">Все категории</option>
          {filters.has("category") && !categories.includes(filters.get("category")!) &&
            <option>{filters.get("category")}</option>}
          {categories.map(category => <option key={category}>{category}</option>)}
        </select>
        <select name="currency" aria-label="Валюта" defaultValue={filters.get("currency") || ""}>
          <option value="">Все валюты</option>
          {currencies.map(currency => (
            <option key={currency || "none"} value={currency || "none"}>{currencyLabel(currency)}</option>
          ))}
        </select>
        <button type="button" className="secondary" aria-expanded={expanded} onClick={() => setExpanded(open => !open)}>
          <Icon name="settings" size={17} />Фильтры
        </button>
      </div>
      <div className={styles.more} hidden={!expanded}>
        <label className="field">Дата от
          <input type="date" name="date_from" defaultValue={filters.get("date_from") || ""} />
        </label>
        <label className="field">Дата до
          <input type="date" name="date_to" defaultValue={filters.get("date_to") || ""} />
        </label>
        <label className="field">Сумма от
          <input type="number" step="0.0001" name="amount_min" defaultValue={filters.get("amount_min") || ""} />
        </label>
        <label className="field">Сумма до
          <input type="number" step="0.0001" name="amount_max" defaultValue={filters.get("amount_max") || ""} />
        </label>
        <label className="field">Тип операции
          <select name="direction" defaultValue={filters.get("direction") || ""}>
            <option value="">Все операции</option>
            <option value="income">Поступления</option>
            <option value="expense">Расходы</option>
          </select>
        </label>
        <label className="field">Метка в файле
          <select name="source_label" defaultValue={filters.get("source_label") || ""}>
            <option value="">Все метки</option>
            <option value="1">Отмеченные (1)</option>
            <option value="0">Без отметки (0)</option>
          </select>
        </label>
        <label className="field">Номер в файле
          <input type="number" name="row_number" min={1} max={2147483647}
            placeholder="CSV с 2, XML с 1" defaultValue={filters.get("row_number") || ""} />
        </label>
      </div>
      <button className="primary" type="submit">Применить</button>
      <button className="text-button" type="reset" onClick={() => {
        setError("");
        onApply(new URLSearchParams());
      }}>Сбросить</button>
      <FormError message={error} />
    </form>
  );
}
