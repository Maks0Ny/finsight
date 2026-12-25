import { useCallback, useState } from "react";
import type { Dataset } from "../../../entities/dataset/dataset.types";
import { currencyLabel, formatMoney } from "../../../entities/transaction/transaction.format";
import { useRequest } from "../../../shared/api/useRequest";
import { LoadState } from "../../../shared/ui/LoadState/LoadState";
import { getDatasetProfile } from "./datasetDetails.api";
import styles from "./DatasetProfile.module.css";

export function DatasetProfile({ dataset }: { dataset: Dataset }) {
  const load = useCallback((signal: AbortSignal) =>
    getDatasetProfile(dataset.organization_id, dataset.id, signal), [dataset.organization_id, dataset.id]);
  const { data, error, reload } = useRequest(load);
  const [index, setIndex] = useState(0);
  const profile = data?.[index];

  if (!data || !profile) return <LoadState error={error} reload={reload} message="Проверяем состав данных…" />;
  const { currency, rows } = profile;
  const stats = [
    ["С датой", profile.dated], ["Категорий", profile.categories],
    ["С меткой", profile.labeled], ["Метка 1", profile.positives], ["Повторы ID", profile.repeated_ids],
  ] as const;
  const amounts = [
    ["До 100", profile.under_100], ["От 100 до 1 000", profile.under_1000],
    ["От 1 000 до 10 000", profile.under_10000], ["От 10 000", profile.over_10000],
  ] as const;

  return (
    <section className="panel padded">
      <header className="panel-heading">
        <div>
          <h2>Состав данных</h2>
          <p>{rows.toLocaleString("ru-RU")} операций · {currencyLabel(currency)}</p>
        </div>
        {data.length > 1 && <select aria-label="Валюта профиля" value={index} onChange={event => setIndex(Number(event.target.value))}>
          {data.map((row, i) => <option key={i} value={i}>{currencyLabel(row.currency)}</option>)}
        </select>}
      </header>
      <dl className={styles.values}>
        {stats.map(([name, count]) => <div key={name}><dt>{name}</dt><dd>{count.toLocaleString("ru-RU")}</dd></div>)}
      </dl>
      <h3>Суммы операций</h3>
      <p className="muted">
        Минимум {formatMoney(profile.minimum, currency)} · Среднее {formatMoney(profile.average, currency, 2)}
        {" · Максимум "}{formatMoney(profile.maximum, currency)}
      </p>
      <p className="muted">Распределение по модулю суммы. Верхняя граница каждого интервала исключена.</p>
      {amounts.map(([name, count]) => (
        <div className={styles.bar} key={name}>
          <span>{name}</span>
          <div><span style={{ width: `${100 * count / rows}%` }} /></div>
          <strong>{count.toLocaleString("ru-RU")}</strong>
        </div>
      ))}
    </section>
  );
}
