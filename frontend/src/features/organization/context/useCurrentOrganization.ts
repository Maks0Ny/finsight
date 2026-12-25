import { useContext } from "react";
import { OrganizationContext } from "./OrganizationContext";

export function useCurrentOrganization() {
  const context = useContext(OrganizationContext);

  if (!context) {
    throw new Error(
      "useCurrentOrganization должен использоваться внутри OrganizationProvider",
    );
  }

  return context;
}
