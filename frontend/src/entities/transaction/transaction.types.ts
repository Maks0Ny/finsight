export type Transaction = {
  id: number;
  source_row_number: number;
  source_transaction_id: string | null;
  transaction_time: string | null;
  amount: string;
  currency: string | null;
  category: string | null;
  description: string | null;
  source_label: 0 | 1 | null;
};

// PostgreSQL NUMERIC возвращается в JSON как строка.
// В смешанной выборке денежные итоги не вычисляются.
export type TransactionSummary = {
  total: number;
  currency: string | null;
  mixed: boolean;
  income: string | null;
  expense: string | null;
  balance: string | null;
  average: string | null;
  labeled: number;
  flagged: number;
  dated: number;
};

export type TransactionPage = {
  items: Transaction[];
  page: number;
  page_size: number;
  summary: TransactionSummary;
  categories: string[];
  currencies: (string | null)[];
};

export type CategoryTotal = {
  category: string | null;
  count: number;
  volume: string;
  income: string;
  expense: string;
};

export type TimelinePoint = {
  date: string;
  income: string;
  expense: string;
};

export type Analytics = {
  summary: TransactionSummary;
  currencies: (string | null)[];
  categories: CategoryTotal[];
  timeline: TimelinePoint[];
  interval: "day" | "week" | "month" | "year";
};
