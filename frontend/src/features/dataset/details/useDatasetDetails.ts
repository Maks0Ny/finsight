import { useCallback, useState } from "react";
import { importing } from "../../../entities/dataset/dataset.format";
import type { Dataset } from "../../../entities/dataset/dataset.types";
import { ApiError } from "../../../shared/api/ApiError";
import { getRequestError, useRequest } from "../../../shared/api/useRequest";
import { getDataset, getImportIssues, processDataset } from "./datasetDetails.api";

function inProgress(data: { dataset: Dataset }) {
  return importing(data.dataset.status);
}

export function useDatasetDetails(organizationId: number, datasetId: number) {
  const [isProcessing, setIsProcessing] = useState(false);
  const [processingError, setProcessingError] = useState("");
  const load = useCallback(async (signal: AbortSignal) => {
    if (!Number.isSafeInteger(datasetId) || datasetId <= 0) throw new ApiError("Некорректный ID", 404);
    const dataset = await getDataset(organizationId, datasetId, signal);
    const issues = dataset.invalid_rows ? await getImportIssues(organizationId, datasetId, signal) : [];
    return { dataset, issues };
  }, [organizationId, datasetId]);

  const result = useRequest(load, inProgress);

  async function process() {
    setProcessingError("");
    setIsProcessing(true);
    try {
      await processDataset(organizationId, datasetId);
      result.reload();
    } catch (error) {
      setProcessingError(getRequestError(error));
    } finally {
      setIsProcessing(false);
    }
  }

  return { ...result, isProcessing, processingError, process };
}
