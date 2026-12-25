import { useState, type KeyboardEvent, type PointerEvent } from "react";
import type { Analytics } from "../../../entities/transaction/transaction.types";
import { formatDay, formatMoney } from "../../../entities/transaction/transaction.format";
import styles from "./CashFlowChart.module.css";

const intervalLabels = { day: "По дням", week: "По неделям", month: "По месяцам", year: "По годам" };
const axisFormat = new Intl.NumberFormat("ru-RU", { notation: "compact", maximumSignificantDigits: 3 });

export function CashFlowChart({ data }: { data: Analytics }) {
  const { timeline, interval, summary } = data;
  const [active, setActive] = useState<number | null>(null);
  const last = timeline.length - 1;
  const index = active === null ? null : Math.min(active, last);
  const point = index !== null ? timeline[index] : null;
  const maximum = Math.max(0, ...timeline.map(item => Math.max(Number(item.income), Number(item.expense)))) || 1;
  const step = 10 ** Math.floor(Math.log10(maximum));
  const top = Math.ceil(maximum / step) * step;

  function x(i: number) {
    return last === 0 ? 500 : i / last * 1000;
  }
  function y(amount: string) {
    return 240 - Number(amount) / top * 240;
  }
  function line(field: "income" | "expense") {
    if (last === 0) return `M0 ${y(timeline[0][field])} H1000`;
    return timeline.map((item, i) => `${i ? "L" : "M"}${x(i)} ${y(item[field])}`).join(" ");
  }
  function handlePointer(event: PointerEvent<HTMLDivElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    const relative = (event.clientX - rect.left) / rect.width;
    setActive(Math.round(Math.min(1, Math.max(0, relative)) * last));
  }
  function handleKey(event: KeyboardEvent<HTMLDivElement>) {
    const current = index ?? 0;
    if (event.key === "ArrowRight") setActive(Math.min(last, current + 1));
    else if (event.key === "ArrowLeft") setActive(Math.max(0, current - 1));
    else if (event.key === "Home") setActive(0);
    else if (event.key === "End") setActive(last);
    else if (event.key === "Escape") setActive(null);
    else return;
    event.preventDefault();
  }

  return (
    <section className={`panel padded ${styles.chart}`}>
      <header className="panel-heading">
        <h2>Движение средств</h2>
        {!!timeline.length && <span className="muted">{intervalLabels[interval]}</span>}
      </header>
      {!timeline.length ? (
        <div className="empty-state"><p>Для графика нужны операции с датой.</p></div>
      ) : (
        <>
          <div className={styles.legend}><span>Поступления</span><span>Расходы</span></div>
          <div className={styles.frame}>
            <div className={styles.scale} aria-hidden="true">
              {[4, 3, 2, 1, 0].map(n => <span key={n}>{axisFormat.format(top * n / 4)}</span>)}
            </div>
            <div className={styles.plot} tabIndex={0} role="slider" aria-label="Движение средств по датам"
              aria-valuemin={0} aria-valuemax={last} aria-valuenow={index ?? 0}
              aria-valuetext={point
                ? `${point.date}, поступления ${formatMoney(point.income, summary.currency)}, расходы ${formatMoney(point.expense, summary.currency)}`
                : "Используйте стрелки для просмотра значений"}
              onFocus={() => setActive(current => current ?? 0)}
              onPointerMove={handlePointer} onPointerDown={handlePointer}
              onPointerLeave={() => setActive(null)} onBlur={() => setActive(null)} onKeyDown={handleKey}>
              <svg viewBox="0 0 1000 240" preserveAspectRatio="none" aria-hidden="true">
                <defs>
                  <linearGradient id="cash-income" x1="0" x2="0" y1="0" y2="1">
                    <stop stopColor="var(--blue)" stopOpacity=".28" />
                    <stop offset="1" stopColor="var(--blue)" stopOpacity=".01" />
                  </linearGradient>
                </defs>
                {[0, 60, 120, 180, 240].map(n => (
                  <path key={n} d={`M0 ${n}H1000`} stroke="var(--control)" strokeDasharray="3 5" />
                ))}
                <path d={line("income") + " L1000 240H0Z"} fill="url(#cash-income)" />
                <path d={line("income")} stroke="var(--blue)" strokeWidth="2.7" fill="none" />
                <path d={line("expense")} stroke="var(--warning)" strokeWidth="2.4" fill="none" />
              </svg>
              {point && index !== null && (
                <div className={styles.cursor} style={{ left: `${x(index) / 10}%` }}>
                  <i style={{ top: `${y(point.income) / 2.4}%` }} />
                  <i style={{ top: `${y(point.expense) / 2.4}%` }} />
                </div>
              )}
              {point && index !== null && (
                <div className={styles.tooltip} style={{ left: `clamp(0px, ${x(index) / 10}% - 84px, 100% - 168px)` }}>
                  <strong>{formatDay(point.date, interval)}</strong>
                  <span>Поступления</span> {formatMoney(point.income, summary.currency)}
                  <span>Расходы</span> {formatMoney(point.expense, summary.currency)}
                </div>
              )}
            </div>
            <div className={styles.dates}>
              {Array.from({ length: Math.min(5, timeline.length) }, (_, i) => {
                const pos = Math.round(i * last / Math.min(4, last || 1));
                return <span key={pos}>{formatDay(timeline[pos].date, interval)}</span>;
              })}
            </div>
          </div>
          {summary.dated < summary.total && <small className="muted">Без даты · {summary.total - summary.dated}</small>}
        </>
      )}
    </section>
  );
}
