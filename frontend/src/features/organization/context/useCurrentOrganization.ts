import {
  useContext,
} from "react";

import {
  OrganizationContext,
} from "./OrganizationContext";

export function useCurrentOrganization() {
  const context = useContext( /*находит ближайший OrganizationContext.Provider выше по дереву компонентов и забирает его value*/
    OrganizationContext,
  );

  if (!context) 
    {
    throw new Error(
      "useCurrentOrganization должен использоваться внутри OrganizationProvider",
    );
  }

  return context;
}