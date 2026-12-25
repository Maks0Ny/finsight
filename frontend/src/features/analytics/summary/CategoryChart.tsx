import { Link } from "react-router";
import type { Analytics } from "../../../entities/transaction/transaction.types";
import { formatMoney } from "../../../entities/transaction/transaction.format";
import styles from "./CategoryChart.module.css";

type CategoryChartProps = { data: Analytics; datasetId: number; filters: URLSearchParams };

export function CategoryChart({ data, datasetId, filters }: CategoryChartProps) {
  const { categories, summary } = data;
  const volume = Number(summary.income) + Number(summary.expense);
  const items = categories.slice(0, 5);

  return (
    <section className="panel padded">
      <header className="panel-heading">
        <div><h2>Оборот по категориям</h2><p>Доля в сумме поступлений и расходов</p></div>
      </header>
      {!items.length && <p className="empty-state">Нет операций за этот период</p>}
      <div className={styles.list}>
        {items.map(item => {
          const percent = volume ? Number(item.volume) / volume * 100 : 0;
          const query = new URLSearchParams(filters);
          query.set("dataset", String(datasetId));
          query.set("currency", summary.currency ?? "none");
          if (item.category) query.set("category", item.category);

          return (
            <div key={item.category || ""} className={styles.category}>
              {item.category ? <Link to={"/transactions?" + query} title={item.category}>{item.category}</Link> :
                <span>Без категории</span>}
              <strong>{formatMoney(item.volume, summary.currency)}</strong>
              <div className={styles.track}><div style={{ width: `${percent}%` }} /></div>
              <small>{percent.toLocaleString("ru-RU", { maximumFractionDigits: 1 })}%</small>
            </div>
          );
        })}
      </div>
    </section>
  );
}
