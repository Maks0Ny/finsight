import type {
  Organization,
} from "../../../entities/organization/organization.types";

import {
  httpClient,
} from "../../../shared/api/httpClient";

export function getOrganizationList(): Promise<Organization[]> {
  return httpClient<Organization[]>(
    "/organizations",
  );
}
