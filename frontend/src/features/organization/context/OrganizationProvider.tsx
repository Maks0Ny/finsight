import {
  type ReactNode,
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  useOrganizations,
} from "../list";

import {
  OrganizationContext,
} from "./OrganizationContext";

const ORGANIZATION_STORAGE_KEY =
  "selected_organization_id";

type OrganizationProviderProps = {
  children: ReactNode;
};

export function OrganizationProvider({
  children,
}: OrganizationProviderProps) {
  const {
    organizations,
    isLoading,
    error,
    reload,
  } = useOrganizations();

  const [
    selectedOrganizationId,
    setSelectedOrganizationId,
  ] = useState<number | null>(() => {
    const savedId = localStorage.getItem(
      ORGANIZATION_STORAGE_KEY,
    );

    return savedId ? Number(savedId) : null;
  });

  useEffect(() => {
    if (organizations.length === 0) {
      setSelectedOrganizationId(null);
      return;
    }

    const selectedOrganizationExists =
      organizations.some( /*проверяет, присутствует ли выбранный ID в полученном массиве*/
        (organization) =>
          organization.id === selectedOrganizationId,
      );

    if (!selectedOrganizationExists) {
      setSelectedOrganizationId(
        organizations[0].id,
      );
    }
  }, [
    organizations,
    selectedOrganizationId,
  ]);

  const selectedOrganization = useMemo( /*запоминает результат и пересчитывает его только при изменении*/
    () =>
      organizations.find( /*ищет один подходящий элемент*/
        (organization) =>
          organization.id === selectedOrganizationId,
      ) ?? null,
    [
      organizations,
      selectedOrganizationId,
    ],
  );

  function selectOrganization(
    organizationId: number,
  ) {
    setSelectedOrganizationId(organizationId);

    localStorage.setItem(
      ORGANIZATION_STORAGE_KEY,
      String(organizationId),
    );
  }

  return (
    <OrganizationContext.Provider /*передаёт данные вниз*/
      value={{ /*общие данные, доступные всем вложенным компонентам*/
        organizations,
        selectedOrganization,
        isLoading,
        error,
        selectOrganization,
        reloadOrganizations: reload,
      }}
    >
      {children}
    </OrganizationContext.Provider>
  );
}