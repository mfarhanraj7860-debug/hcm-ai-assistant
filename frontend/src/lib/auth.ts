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
  companyId?: string;
  companyName?: string;
  employeeId?: string;
  employeeName?: string;
  selectedCompanyId?: string;
  selectedEmployeeId?: string;
  bearerToken?: string;
}

const ROLE_KEY = "hcm-manual-role";
const IDENTITY_KEY = "hcm-manual-identity";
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
  try {
    const stored: unknown = JSON.parse(
      sessionStorage.getItem(IDENTITY_KEY) || "null",
    );
    if (!stored || typeof stored !== "object" || !("role" in stored))
      return null;
    const role = stored.role;
    if (typeof role !== "string" || !isRole(role)) return null;
    const data = stored as Record<string, unknown>;
    const fields = [
      "companyId",
      "companyName",
      "employeeId",
      "employeeName",
      "selectedCompanyId",
      "selectedEmployeeId",
    ] as const;
    const identity: AuthContext = { role };
    for (const field of fields) {
      if (typeof data[field] === "string") identity[field] = data[field];
    }
    return identity;
  } catch {
    return null;
  }
}

export function setManualIdentity(identity: AuthContext): void {
  const { bearerToken: _bearerToken, ...manualIdentity } = identity;
  void _bearerToken;
  sessionStorage.setItem(IDENTITY_KEY, JSON.stringify(manualIdentity));
  sessionStorage.removeItem(ROLE_KEY);
  memoryContext = manualIdentity;
}

export function clearAuthContext(): void {
  memoryContext = null;
  sessionStorage.removeItem(ROLE_KEY);
  sessionStorage.removeItem(IDENTITY_KEY);
}

// The real HCM will supply an in-memory bearerToken to AuthProvider later.
// Current mock role choices use the backend's public development token fixtures.
export function getRequestToken(context: AuthContext): string {
  if (context.bearerToken) return context.bearerToken;
  if (context.role === "credit_manager" && context.selectedCompanyId)
    return `credit-manager:${context.selectedCompanyId}`;
  if (context.role === "employee" && context.selectedEmployeeId)
    return `employee:${context.selectedEmployeeId}`;
  return mockTokens[context.role];
}

type AuthValue = {
  auth: AuthContext | null;
  selectIdentity: (identity: AuthContext) => void;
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

  function selectIdentity(identity: AuthContext) {
    setManualIdentity(identity);
    setAuth(getAuthContext());
  }

  function clear() {
    clearAuthContext();
    setAuth(null);
  }

  return createElement(
    AuthStateContext.Provider,
    { value: { auth, selectIdentity, clear } },
    children,
  );
}

export function useAuth(): AuthValue {
  const context = useContext(AuthStateContext);
  if (!context) throw new Error("AuthProvider is missing");
  return context;
}
