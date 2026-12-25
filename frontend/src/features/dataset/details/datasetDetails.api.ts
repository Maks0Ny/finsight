import { httpClient } from "../../../shared/api/httpClient";
import type { Dataset, ImportIssue, CurrencyProfile } from "../../../entities/dataset/dataset.types";

export function getDataset(organizationId: number, datasetId: number, signal: AbortSignal) {
  return httpClient<Dataset>(`/organizations/${organizationId}/datasets/${datasetId}`, { signal });
}

export function getImportIssues(organizationId: number, datasetId: number, signal: AbortSignal) {
  return httpClient<ImportIssue[]>(`/organizations/${organizationId}/datasets/${datasetId}/issues`, { signal });
}

export function processDataset(organizationId: number, datasetId: number) {
  return httpClient<Dataset>(
    `/organizations/${organizationId}/datasets/${datasetId}/process`,
    { method: "POST" },
  );
}


export function setArchived(organizationId: number, datasetId: number, archived: boolean) {
  return httpClient<Dataset>(
    `/organizations/${organizationId}/datasets/${datasetId}/archive`,
    { method: "PATCH", body: JSON.stringify({ archived }) },
  );
}

export function getDatasetProfile(organizationId: number, datasetId: number, signal: AbortSignal) {
  return httpClient<CurrencyProfile[]>(`/organizations/${organizationId}/datasets/${datasetId}/profile`, { signal });
}
