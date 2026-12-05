import { ArrowRight, Coins, FileText, Sparkles } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { Card } from '../../components/Card'
import { useAuth } from '../../lib/auth'
import { roleLabels, type Role } from '../../lib/roles'

const roles = [
  { id: 'employee', description: 'View your credits and ask about company policies.', Icon: Sparkles },
  { id: 'credit_manager', description: 'Manage employee credits and policy versions.', Icon: Coins },
  { id: 'product_owner', description: 'Review and manage company policies.', Icon: FileText },
] as const

export function RoleSelectionPage() {
  const { selectRole } = useAuth()
  const navigate = useNavigate()

  function choose(role: Role) {
    selectRole(role)
    navigate('/chat')
  }

  return <main className="mx-auto flex min-h-screen max-w-5xl flex-col justify-center px-5 py-16"><p className="eyebrow">HCM AI Assistant</p><h1 className="mb-3 text-3xl font-semibold">Select role</h1><p className="mb-8 max-w-xl text-ink-muted">Choose a development role to explore the assistant.</p><div className="grid gap-4 md:grid-cols-3">{roles.map(({ id, description, Icon }) => <Card key={id} className="!p-0"><button type="button" className="flex h-full w-full flex-col items-start rounded-2xl p-6 text-left transition-colors hover:bg-accent-soft" onClick={() => choose(id)}><Icon size={24} strokeWidth={1.75} className="mb-7 text-accent" /><span className="mb-2 text-lg font-semibold">{roleLabels[id]}</span><span className="min-h-14 text-sm text-ink-muted">{description}</span><span className="mt-6 flex items-center gap-2 text-sm font-medium text-accent">Continue <ArrowRight size={17} /></span></button></Card>)}</div></main>
}
