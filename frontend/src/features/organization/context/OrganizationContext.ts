import {
  createContext,
} from "react";

import type {
  Organization,
} from "../../../entities/organization/organization.types";

export type OrganizationContextValue = {
  organizations: Organization[];
  selectedOrganization: Organization | null;
  isLoading: boolean;
  error: string;
  selectOrganization: (organizationId: number) => void;
  reloadOrganizations: () => Promise<void>;
};

export const OrganizationContext =
  createContext<OrganizationContextValue | null>(null);