import { httpClient } from "../../../shared/api/httpClient";
import type { Analytics } from "../../../entities/transaction/transaction.types";

export function getAnalytics(
  organizationId: number, datasetId: number, query: string, signal: AbortSignal,
) {
  return httpClient<Analytics>(
    `/organizations/${organizationId}/datasets/${datasetId}/analytics?${query}`,
    { signal },
  );
}
