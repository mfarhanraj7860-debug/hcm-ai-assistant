import type { InputHTMLAttributes, ReactNode } from "react";

type Props = InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  hint?: ReactNode;
};

export function FormField({
  label,
  hint,
  id,
  className = "",
  ...props
}: Props) {
  return (
    <div>
      <label className="app-label" htmlFor={id}>
        {label}
      </label>
      <input className={`app-field ${className}`} id={id} {...props} />
      {hint && <p className="mt-2 text-sm text-ink-muted">{hint}</p>}
    </div>
  );
}
