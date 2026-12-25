import type { TransactionPage } from "../../../entities/transaction/transaction.types";
import { httpClient } from "../../../shared/api/httpClient";

// Передаём только параметры, которые поддерживает сервер.
// Номер страницы и сортировка не должны ограничивать выгрузку отчёта.
const filterNames = ["q", "row_number", "category", "currency", "date_from", "date_to", "source_label", "direction", "amount_min", "amount_max"];

export function getFilters(params: URLSearchParams) {
  const filters = new URLSearchParams();
  for (const name of filterNames) {
    const value = params.get(name);
    if (value) filters.set(name, value);
  }
  return filters;
}

export function getTransactions(
  organizationId: number, datasetId: number, query: string, signal: AbortSignal,
) {
  return httpClient<TransactionPage>(
    `/organizations/${organizationId}/datasets/${datasetId}/transactions?${query}`,
    { signal },
  );
}

export type Conversion = {
  currency: string;
  rate_date: string;
  requested_date: string;
  nominal: number;
  rubles: string;
  amount_rub: string;
};

export function convertAmount(organizationId: number, datasetId: number, transactionId: number) {
  return httpClient<Conversion>(
    `/organizations/${organizationId}/datasets/${datasetId}/transactions/${transactionId}/conversion`,
  );
}
