import { createContext } from "react";

import type { User } from "@/auth";

export type AuthContextType = {
  authenticated: boolean;
  user: User | null;
  loading: boolean;
  organizationId: string | null;
  checkSession: () => Promise<void>;
  signOut: () => Promise<void>;
};

export const AuthContext = createContext<AuthContextType | undefined>(undefined);
