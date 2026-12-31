import { useContext } from "react";

import { OrganizationContext } from "@/contexts/OrganizationContext.shared";

export function useOrganization() {
  const context = useContext(OrganizationContext);
  if (context === undefined) {
    throw new Error("useOrganization must be used within an OrganizationContextProvider");
  }
  return context;
}
