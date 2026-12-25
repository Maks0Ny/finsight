import { useCallback } from "react";
import { useRequest } from "../../../shared/api/useRequest";
import { getAnalytics } from "./analytics.api";

export function useAnalytics(organizationId: number, datasetId: number, query = "") {
  const load = useCallback((signal: AbortSignal) =>
    getAnalytics(organizationId, datasetId, query, signal),
    [organizationId, datasetId, query],
  );
  return useRequest(load);
}
