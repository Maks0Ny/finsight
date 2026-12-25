export type Dataset = {
  id: number;
  organization_id: number;
  uploaded_by_user_id: number;

  name: string;
  original_filename: string;
  file_size_bytes: number;
  format: string;

  status: string;
  adapter_name: string | null;
  attempt_number: number;
  archived_at: string | null;
  started_at: string | null;

  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  imported_rows: number;
  error_message: string | null;

  created_at: string;
  updated_at: string;
  completed_at: string | null;
};

export type ImportIssue = {
  row_number: number;
  message: string;
};


export type CurrencySample = {
  currency: string | null;
  rows: number;
  labeled: number;
  positives: number;
};

export type CurrencyProfile = CurrencySample & {
  dated: number;
  categories: number;
  repeated_ids: number;
  minimum: string;
  maximum: string;
  average: string;
  under_100: number;
  under_1000: number;
  under_10000: number;
  over_10000: number;
};
