import { Fragment, useState } from "react";
import type { Transaction } from "../../../entities/transaction/transaction.types";
import { formatMoney } from "../../../entities/transaction/transaction.format";
import { formatDate } from "../../../entities/dataset/dataset.format";
import { CurrencyConversion } from "./CurrencyConversion";
import { Icon } from "../../../shared/ui/Icon/Icon";
import styles from "./TransactionTable.module.css";

type TableProps = {
  organizationId: number;
  datasetId: number;
  transactions: Transaction[];
  timeZone: string;
};

export function TransactionTable({ organizationId, datasetId, transactions, timeZone }: TableProps) {
  const [expanded, setExpanded] = useState<number | null>(null);

  if (!transactions.length) {
    return <p className="empty-state">По выбранным условиям операций нет.</p>;
  }

  return (
    <div className="table-wrapper">
      <table className={`data-table ${styles.table}`}>
        <thead>
          <tr>
            <th>Операция</th>
            <th>Дата и время</th>
            <th>Категория</th>
            <th>Метка в файле</th>
            <th className="numeric">Сумма</th>
          </tr>
        </thead>
        <tbody>
          {transactions.map(row => {
            const open = expanded === row.id;
            const positive = Number(row.amount) > 0;
            return (
              <Fragment key={row.id}>
                <tr className={styles.row}>
                  <td>
                    <button className={styles.description} type="button" aria-expanded={open}
                      onClick={() => setExpanded(open ? null : row.id)}>
                      <Icon name={open ? "down" : "next"} size={16} />
                      <span>{row.description || row.source_transaction_id || `Строка ${row.source_row_number}`}</span>
                    </button>
                  </td>
                  <td>{formatDate(row.transaction_time, timeZone)}</td>
                  <td>{row.category || "Без категории"}</td>
                  <td data-marked={row.source_label === 1}>
                    {row.source_label === 1 ? <span className="tag pending">Отмечена в файле</span>
                      : row.source_label === 0 ? "Нет" : "—"}
                  </td>
                  <td className="numeric">
                    <strong className={positive ? "positive" : ""}>
                      {positive ? "+" : ""}{formatMoney(row.amount, row.currency, 4)}
                    </strong>
                  </td>
                </tr>
                {open && (
                  <tr className={styles.details}>
                    <td colSpan={5}>
                      <div>
                        <span>Номер в файле <b>{row.source_row_number}</b></span>
                        <span>Исходный ID <b>{row.source_transaction_id ?? "—"}</b></span>
                        <span>Валюта <b>{row.currency || "Не указана"}</b></span>
                        <span>Метка источника <b>{row.source_label ?? "Не указана"}</b></span>
                      </div>
                      {row.transaction_time && row.currency && row.currency !== "RUB" &&
                        <CurrencyConversion organizationId={organizationId} datasetId={datasetId} transactionId={row.id} />}
                    </td>
                  </tr>
                )}
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
