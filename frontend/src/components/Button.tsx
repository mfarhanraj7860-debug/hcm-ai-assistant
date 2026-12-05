import type { ButtonHTMLAttributes, ReactNode } from "react";

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  children: ReactNode;
  variant?: "primary" | "secondary";
};

export function Button({
  children,
  className = "",
  variant = "primary",
  ...props
}: Props) {
  return (
    <button
      className={`app-button ${variant === "secondary" ? "app-button-secondary" : ""} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
