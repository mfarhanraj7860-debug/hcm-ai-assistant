import { ArrowRight, Coins, FileText, Sparkles } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { Card } from "../../components/Card";
import { useAuth } from "../../lib/auth";
import { apiRequest, ApiError } from "../../lib/api";
import { roleLabels, type Role } from "../../lib/roles";
import type { Identity } from "../../lib/types";
import { useState } from "react";

const roles = [
  {
    id: "employee",
    description: "View your credits and ask about company policies.",
    Icon: Sparkles,
  },
  {
    id: "credit_manager",
    description: "Manage employee credits and policy versions.",
    Icon: Coins,
  },
  {
    id: "product_owner",
    description: "Review and manage company policies.",
    Icon: FileText,
  },
] as const;

export function RoleSelectionPage() {
  const { selectRole, clear } = useAuth();
  const navigate = useNavigate();
  const [busy, setBusy] = useState<Role | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function choose(role: Role) {
    setBusy(role);
    setError(null);
    selectRole(role);
    try {
      const identity = await apiRequest<Identity>("/me");
      if (identity.role !== role)
        throw new ApiError(
          403,
          "The selected role was not verified by the backend.",
        );
      navigate("/chat");
    } catch (failure) {
      clear();
      setError(
        failure instanceof ApiError
          ? failure.message
          : "The selected role could not be verified.",
      );
    } finally {
      setBusy(null);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-5xl flex-col justify-center px-5 py-16">
      <p className="eyebrow">HCM AI Assistant</p>
      <h1 className="mb-3 text-3xl font-semibold">Select role</h1>
      <p className="mb-8 max-w-xl text-ink-muted">
        Choose a development role to explore the assistant.
      </p>
      {error && (
        <div className="app-alert-error mb-5" role="alert">
          {error}
        </div>
      )}
      <div className="grid gap-4 md:grid-cols-3">
        {roles.map(({ id, description, Icon }) => (
          <Card key={id} className="!p-0">
            <button
              type="button"
              disabled={busy !== null}
              className="flex h-full w-full flex-col items-start rounded-2xl p-6 text-left transition-colors hover:bg-accent-soft"
              onClick={() => void choose(id)}
            >
              <Icon size={24} strokeWidth={1.75} className="mb-7 text-accent" />
              <span className="mb-2 text-lg font-semibold">
                {roleLabels[id]}
              </span>
              <span className="min-h-14 text-sm text-ink-muted">
                {description}
              </span>
              <span className="mt-6 flex items-center gap-2 text-sm font-medium text-accent">
                {busy === id ? "Checking role…" : "Continue"}{" "}
                <ArrowRight size={17} />
              </span>
            </button>
          </Card>
        ))}
      </div>
    </main>
  );
}
