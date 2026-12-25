import { useEffect, useState } from "react";
import type { OrganizationMember } from "../../../entities/organization/organization.types";
import { getMembers } from "./members.api";
import { getMembersError } from "./members.errors";

export function useMembers(organizationId?: number) {
  const [members, setMembers] = useState<OrganizationMember[]>([]);
  const [loadedId, setLoadedId] = useState<number>();
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    if (!organizationId) return;
    const controller = new AbortController();
    setLoadedId(undefined);
    setError("");

    getMembers(organizationId, controller.signal)
      .then(result => {
        if (!controller.signal.aborted) setMembers(result);
      })
      .catch(error => {
        if (controller.signal.aborted) return;
        setMembers([]);
        setError(getMembersError(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadedId(organizationId);
      });
    return () => controller.abort();
  }, [organizationId, refreshKey]);

  // Пока идёт новый запрос, нельзя использовать роль в предыдущей организации.
  const isLoading = !!organizationId && loadedId !== organizationId;
  return {
    members: isLoading || !organizationId ? [] : members,
    isLoading,
    error: isLoading ? "" : error,
    reload: () => setRefreshKey(key => key + 1),
  };
}
