import type { JobStatus } from "../../shared/api/worker";
import type { Transaction } from "../transaction/transaction.types";

export const modelNames = {
  linear_regression: "Линейная регрессия",
  logistic_regression: "Логистическая регрессия",
  decision_tree: "Дерево решений",
};

export type ModelType = keyof typeof modelNames;
export type ExperimentParameters = {
  features: "both" | "calendar" | "category";
  epochs: number;
  learning_rate: number;
  test_fraction: number;
  seed: number;
  threshold: number;
  balance_classes: boolean;
  auto_threshold: boolean;
  max_depth: number;
  min_samples_split: number;
  min_samples_leaf: number;
  loss: "mse" | "mae" | "huber";
  regularization: "none" | "l1" | "l2";
  strength: number;
  source_experiment_id?: number;
  source_dataset_id?: number;
};

export type ExperimentRequest = Partial<ExperimentParameters> & {
  model_type: ModelType;
  currency: string | null;
};

export type Experiment = {
  id: number;
  dataset_id: number;
  created_by_user_id: number;
  model_type: ModelType;
  status: JobStatus;
  created_at: string;
  error_message: string | null;
  currency: string | null;
  train_rows: number;
  test_rows: number;
  prediction_rows: number;
  feature_names: string[];
  loss_history: number[];
  decision_threshold: number;
  hyperparameters: ExperimentParameters;
  metrics: Record<string, number | null>;
  deviations: {
    row: number;
    actual: string;
    predicted: number;
    difference: number;
  }[];
};

export type Prediction = {
  transaction: Transaction;
  sample: "train" | "test" | "inference";
  probability: number | null;
  predicted_label: number | null;
  predicted_amount: number | null;
  difference: number | null;
  explanation: string[];
};

export type PredictionPage = {
  items: Prediction[];
  total: number;
  page: number;
  page_size: number;
  flagged: number | null;
};
