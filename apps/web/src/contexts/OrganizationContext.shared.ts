import { createContext } from "react";

export type Membership = {
  id: string;
  user_id: string;
  organization_id: string;
  role: string;
  status: string;
  invitation_source: string | null;
  created_at: string;
  updated_at: string;
};

export type Organization = {
  id: string;
  name: string;
  slug: string;
  status: string;
  country: string | null;
  timezone: string | null;
  default_currency: string | null;
  created_at: string;
  updated_at: string;
};

export type OrganizationContextType = {
  activeOrganization: Organization | null;
  organizations: Record<string, Organization>;
  memberships: Membership[];
  loading: boolean;
  error: string | null;
  switchOrganization: (organizationId: string) => Promise<void>;
};

export const OrganizationContext = createContext<OrganizationContextType | undefined>(undefined);
