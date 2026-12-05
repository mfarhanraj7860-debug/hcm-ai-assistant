import type { ReactNode } from 'react'
import type { Role } from '../lib/roles'
import { Sidebar } from './Sidebar'

export function AppLayout({ role, children }: { role: Role; children: ReactNode }) {
  return <div className="app-shell"><Sidebar role={role} /><main className="app-main">{children}</main></div>
}
