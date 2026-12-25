import type { Organization } from "../../../entities/organization/organization.types";
import { httpClient } from "../../../shared/api/httpClient";

export function saveOrganization(id: number, data: Pick<Organization, "name" | "base_currency" | "timezone">) {
  return httpClient<Organization>(`/organizations/${id}`, { method: "PATCH", body: JSON.stringify(data) });
}

export type AuditEvent = {
  id: number;
  actor_user_id: number;
  action: string;
  resource_id: number;
  created_at: string;
};

export function getEvents(id: number, signal: AbortSignal) {
  return httpClient<AuditEvent[]>(`/organizations/${id}/events`, { signal });
}
