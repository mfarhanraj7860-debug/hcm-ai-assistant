import { createContext, useContext, useState, type ReactNode } from 'react'
import { useLocation } from 'react-router-dom'
import { pageTitles } from '../lib/roles'

type SidebarState = {
  expanded: boolean
  setExpanded: (value: boolean) => void
}

const SidebarContext = createContext<SidebarState | null>(null)

export function SidebarProvider({ children }: { children: ReactNode }) {
  const { pathname } = useLocation()
  const [expanded, setExpanded] = useState(() => pathname in pageTitles)
  return <SidebarContext.Provider value={{ expanded, setExpanded }}>{children}</SidebarContext.Provider>
}

// Provider and hook share one context; Fast Refresh can remount this small provider.
// eslint-disable-next-line react-refresh/only-export-components
export function useSidebar() {
  const context = useContext(SidebarContext)
  if (!context) throw new Error('SidebarProvider is missing')
  return context
}
