import { createContext } from "react";
import type { MemberRole, Organization, OrganizationMember } from "../../../entities/organization/organization.types";
import type { User } from "../../../entities/user/user.types";

export type OrganizationContextValue = {
  user: User;
  updateUser: (user: User) => void;
  organizations: Organization[];
  selectedOrganization: Organization | null;
  isLoading: boolean;
  error: string;
  selectOrganization: (organizationId: number) => void;
  addOrganization: (organization: Organization) => void;
  updateOrganization: (organization: Organization) => void;
  reloadOrganizations: () => void;

  role: MemberRole | null;
  members: OrganizationMember[];
  membersLoading: boolean;
  membersError: string;
  reloadMembers: () => void;
};

export const OrganizationContext = createContext<OrganizationContextValue | null>(null);
