import { Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from './AppLayout'
import { SidebarProvider } from './SidebarContext'
import { pageTitles, type PagePath } from '../lib/roles'

function Placeholder({ path }: { path: PagePath }) {
  return <h1 className="page-heading">{pageTitles[path]}</h1>
}

export function App() {
  return <SidebarProvider><Routes><Route path="/" element={<Navigate to="/chat" replace />} />{(Object.keys(pageTitles) as PagePath[]).map(path => <Route key={path} path={path} element={<AppLayout role="employee"><Placeholder path={path} /></AppLayout>} />)}<Route path="*" element={<Navigate to="/chat" replace />} /></Routes></SidebarProvider>
}
