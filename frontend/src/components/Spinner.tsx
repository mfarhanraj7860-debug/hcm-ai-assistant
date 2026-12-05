export function Spinner({ label = "Loading…" }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-3 text-ink-muted">
      <span
        className="h-5 w-5 animate-spin rounded-full border-2 border-accent border-t-transparent"
        aria-hidden="true"
      />
      {label}
    </div>
  );
}
