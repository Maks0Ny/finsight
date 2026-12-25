import { useCallback } from "react";
import type { Dataset } from "../../../entities/dataset/dataset.types";
import { importing } from "../../../entities/dataset/dataset.format";
import { useRequest } from "../../../shared/api/useRequest";
import { getDatasetList } from "./datasetList.api";
import { getDatasetListError } from "./datasetList.errors";

function inProgress(datasets: Dataset[]) {
  return datasets.some(dataset => importing(dataset.status));
}

export function useDatasetList(organizationId: number, refreshKey = 0, archived = false) {
  const load = useCallback((signal: AbortSignal) =>
    getDatasetList(organizationId, signal, archived), [organizationId, refreshKey, archived]);
  const { data, ...state } = useRequest(load, inProgress, getDatasetListError);
  return { datasets: data ?? [], ...state };
}
