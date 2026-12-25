import type {
  Organization,
} from "../../../entities/organization/organization.types";

import {
  httpClient,
} from "../../../shared/api/httpClient";

import type { CreateOrganizationRequest } from "./createOrganization.types";

export function createOrganization(
  data: CreateOrganizationRequest,
): Promise<Organization> {
  return httpClient<Organization>("/organizations/create", {
    method: "POST",
    body: JSON.stringify(data),
  });
}
