import { datasetStatuses } from "../../../entities/dataset/dataset.format";

export function DatasetStatus({ status }: { status: string }) {
  const color = status === "ready" ? "positive"
    : status === "invalid" || status === "failed" ? "negative"
    : status === "uploaded" ? "" : "pending";

  return <span className={`tag ${color}`}>{datasetStatuses[status] ?? status}</span>;
}
