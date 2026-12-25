import type { TransactionSummary } from "../../../entities/transaction/transaction.types";
import { formatMoney } from "../../../entities/transaction/transaction.format";
import { Icon, type IconName } from "../../../shared/ui/Icon/Icon";
import styles from "./SummaryCards.module.css";

export function SummaryCards({ summary }: { summary: TransactionSummary }) {
  const cards: { title: string; value: string; icon: IconName }[] = [
    { title: "Поступления", value: formatMoney(summary.income, summary.currency), icon: "income" },
    { title: "Расходы", value: formatMoney(summary.expense, summary.currency), icon: "expense" },
    { title: "Разница", value: formatMoney(summary.balance, summary.currency), icon: "balance" },
    { title: "Операции", value: summary.total.toLocaleString("ru-RU"), icon: "transactions" },
  ];

  return (
    <div className={styles.wrapper}>
      <div className={styles.cards}>
        {cards.map(card => (
          <article className={`panel ${styles.card}`} key={card.title}>
            <span><Icon name={card.icon} size={19} />{card.title}</span>
            <strong title={card.value}>{card.value}</strong>
          </article>
        ))}
      </div>
      {summary.mixed ? (
        <p className="notice">В выборке несколько валют. Выберите одну валюту, чтобы увидеть денежные итоги.</p>
      ) : summary.total > 0 && !summary.currency && (
        <p className="muted">В исходных строках нет кода валюты. Суммы показаны без пересчёта.</p>
      )}
    </div>
  );
}
