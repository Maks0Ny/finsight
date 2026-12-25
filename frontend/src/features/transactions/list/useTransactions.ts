import { useCallback } from "react";
import { useRequest } from "../../../shared/api/useRequest";
import { getTransactions } from "./transactionList.api";

export function useTransactions(organizationId: number, datasetId: number, query: string) {
  const load = useCallback((signal: AbortSignal) =>
    getTransactions(organizationId, datasetId, query, signal),
    [organizationId, datasetId, query],
  );
  return useRequest(load);
}
