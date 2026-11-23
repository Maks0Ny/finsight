import {
  useCallback,
  useEffect,
  useState,
} from "react";

import type {
  Organization,
} from "../../../entities/organization/organization.types";

import {
  getOrganizationList,
} from "./organizationList.api";

import {
  getOrganizationListError,
} from "./organization.errors";

export function useOrganizations() {
  const [
    organizations,
    setOrganizations,
  ] = useState<Organization[]>([]);

  const [
    isLoading,
    setIsLoading,
  ] = useState(true);

  const [
    error,
    setError,
  ] = useState("");

  const loadOrganizations = useCallback(
    async function () {
      setIsLoading(true);
      setError("");

      try {
        const receivedOrganizations =
          await getOrganizationList();

        setOrganizations(receivedOrganizations);
      } catch (loadError) {
        setOrganizations([]);

        setError(
          getOrganizationListError(loadError),
        );
      } finally {
        setIsLoading(false);
      }
    },
    [],
  );

  useEffect(() => {
    void loadOrganizations();
  }, [loadOrganizations]);

  return {
    organizations,
    isLoading,
    error,
    reload: loadOrganizations,
  };
}