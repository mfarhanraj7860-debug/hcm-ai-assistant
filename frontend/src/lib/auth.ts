import {
  createContext,
  createElement,
  useContext,
  useState,
  type ReactNode,
} from "react";
import { type Role } from "./roles";

export interface AuthContext {
  role: Role;
  bearerToken?: string;
}

const ROLE_KEY = "hcm-manual-role";
const mockTokens: Record<Role, string> = {
  employee: "employee",
  credit_manager: "credit-manager",
  product_owner: "product-owner",
};

let memoryContext: AuthContext | null = null;

function isRole(value: string | null): value is Role {
  return (
    value === "employee" ||
    value === "credit_manager" ||
    value === "product_owner"
  );
}

export function getAuthContext(): AuthContext | null {
  if (memoryContext) return memoryContext;
  const stored = sessionStorage.getItem(ROLE_KEY);
  return isRole(stored) ? { role: stored } : null;
}

export function setManualRole(role: Role): void {
  sessionStorage.setItem(ROLE_KEY, role);
  memoryContext = { role };
}

export function clearAuthContext(): void {
  memoryContext = null;
  sessionStorage.removeItem(ROLE_KEY);
}

// The real HCM will supply an in-memory bearerToken to AuthProvider later.
// Current mock role choices use the backend's public development token fixtures.
export function getRequestToken(context: AuthContext): string {
  return context.bearerToken ?? mockTokens[context.role];
}

type AuthValue = {
  auth: AuthContext | null;
  selectRole: (role: Role) => void;
  clear: () => void;
};

const AuthStateContext = createContext<AuthValue | null>(null);

export function AuthProvider({
  children,
  initialAuth,
}: {
  children: ReactNode;
  initialAuth?: AuthContext;
}) {
  const [auth, setAuth] = useState<AuthContext | null>(() => {
    if (initialAuth) {
      memoryContext = initialAuth;
      return initialAuth;
    }
    return getAuthContext();
  });

  function selectRole(role: Role) {
    setManualRole(role);
    setAuth(getAuthContext());
  }

  function clear() {
    clearAuthContext();
    setAuth(null);
  }

  return createElement(
    AuthStateContext.Provider,
    { value: { auth, selectRole, clear } },
    children,
  );
}

export function useAuth(): AuthValue {
  const context = useContext(AuthStateContext);
  if (!context) throw new Error("AuthProvider is missing");
  return context;
}
