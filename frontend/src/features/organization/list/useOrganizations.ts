import { useEffect, useState } from "react";
import type { Organization } from "../../../entities/organization/organization.types";
import { getOrganizationList } from "./organizationList.api";
import { getOrganizationListError } from "./organization.errors";

export function useOrganizations() {
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setIsLoading(true);
    setError("");

    getOrganizationList(controller.signal)
      .then(result => {
        if (!controller.signal.aborted) setOrganizations(result);
      })
      .catch(error => {
        if (!controller.signal.aborted) setError(getOrganizationListError(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setIsLoading(false);
      });

    return () => controller.abort();
  }, [refreshKey]);

  function append(organization: Organization) {
    setOrganizations(current =>
      [...current.filter(item => item.id !== organization.id), organization].sort((a, b) => a.name.localeCompare(b.name, "ru")),
    );
  }

  return { organizations, isLoading, error, append, reload: () => setRefreshKey(key => key + 1) };
}
