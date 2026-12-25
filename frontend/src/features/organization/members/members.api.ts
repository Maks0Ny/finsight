import { httpClient } from "../../../shared/api/httpClient";
import type { OrganizationMember } from "../../../entities/organization/organization.types";
import type { AddMemberRequest } from "./members.types";

export function getMembers(organizationId: number, signal?: AbortSignal) {
  return httpClient<OrganizationMember[]>(`/organizations/${organizationId}/members`, { signal });
}

export function addMember(organizationId: number, data: AddMemberRequest) {
  return httpClient<OrganizationMember>(`/organizations/${organizationId}/members`, {
    method: "POST",
    body: JSON.stringify(data),
  });
}


export function changeMember(organizationId: number, userId: number, role: AddMemberRequest["role"] | null) {
  return httpClient<void>(`/organizations/${organizationId}/members/${userId}`, role
    ? { method: "PATCH", body: JSON.stringify({ role }) }
    : { method: "DELETE" });
}
