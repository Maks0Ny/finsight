import { type ReactNode, useEffect, useState } from "react";
import type { User } from "../../../entities/user/user.types";
import type { Organization } from "../../../entities/organization/organization.types";
import { useOrganizations } from "../list";
import { useMembers } from "../members/useMembers";
import { OrganizationContext } from "./OrganizationContext";

const ORGANIZATION_STORAGE_KEY = "selected_organization_id";

type OrganizationProviderProps = {
  user: User;
  updateUser: (user: User) => void;
  children: ReactNode;
};

export function OrganizationProvider({ user, updateUser, children }: OrganizationProviderProps) {
  const { organizations, isLoading, error, reload, append } = useOrganizations();
  const [selectedId, setSelectedId] = useState(
    () => Number(localStorage.getItem(ORGANIZATION_STORAGE_KEY)),
  );

  // Проверяем сохранённый ID только после получения списка с сервера.
  const selectedOrganization =
    organizations.find(organization => organization.id === selectedId) ?? organizations[0] ?? null;
  const team = useMembers(selectedOrganization?.id);
  const role = team.members.find(member => member.user_id === user.id)?.role ?? null;

  useEffect(() => {
    if (isLoading || error) return;
    if (selectedOrganization) {
      localStorage.setItem(ORGANIZATION_STORAGE_KEY, String(selectedOrganization.id));
    } else {
      localStorage.removeItem(ORGANIZATION_STORAGE_KEY);
    }
  }, [selectedOrganization, isLoading, error]);

  function addOrganization(organization: Organization) {
    append(organization);
    setSelectedId(organization.id);
  }

  return (
    <OrganizationContext.Provider value={{
      user,
      updateUser,
      organizations,
      selectedOrganization,
      isLoading,
      error,
      selectOrganization: setSelectedId,
      addOrganization,
      updateOrganization: append,
      reloadOrganizations: reload,
      role,
      members: team.members,
      membersLoading: team.isLoading,
      membersError: team.error,
      reloadMembers: team.reload,
    }}>
      {children}
    </OrganizationContext.Provider>
  );
}
