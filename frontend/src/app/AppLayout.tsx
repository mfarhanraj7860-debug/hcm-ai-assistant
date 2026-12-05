import type { ReactNode } from "react";
import type { Role } from "../lib/roles";
import { Sidebar } from "./Sidebar";

export function AppLayout({
  role,
  children,
  chat = false,
}: {
  role: Role;
  children: ReactNode;
  chat?: boolean;
}) {
  return (
    <div className="app-shell">
      <Sidebar role={role} />
      <main className={`app-main ${chat ? "app-main-chat" : ""}`}>
        {children}
      </main>
    </div>
  );
}
