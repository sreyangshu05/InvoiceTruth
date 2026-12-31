// Button Component
//
// Reusable button component with variants and states using CSS variable design system.

import { forwardRef, type ButtonHTMLAttributes } from "react";

export type ButtonVariant = "primary" | "secondary" | "outline" | "ghost" | "danger" | "success";
export type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
  fullWidth?: boolean;
}

const variantStyles: Record<ButtonVariant, string> = {
  primary:
    "bg-[var(--color-action)] text-[var(--color-action-text)] hover:bg-[var(--color-action-hover)] focus-visible:ring-[var(--color-focus)]",
  secondary:
    "bg-[var(--color-surface-subtle)] text-[var(--color-text)] hover:bg-[var(--color-border)] focus-visible:ring-[var(--color-border-control)]",
  outline:
    "border border-[var(--color-border)] bg-transparent hover:bg-[var(--color-surface-subtle)] focus-visible:ring-[var(--color-border-control)]",
  ghost:
    "bg-transparent hover:bg-[var(--color-surface-subtle)] focus-visible:ring-[var(--color-border-control)]",
  danger:
    "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)] hover:bg-[var(--color-blocking-text)] hover:text-white focus-visible:ring-[var(--color-blocking-text)]",
  success:
    "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)] hover:bg-[var(--color-verified-text)] hover:text-white focus-visible:ring-[var(--color-verified-text)]",
};

const sizeStyles: Record<ButtonSize, string> = {
  sm: "px-3 py-1.5 text-sm gap-1.5",
  md: "px-4 py-2 text-sm gap-2",
  lg: "px-6 py-3 text-base gap-2",
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      variant = "primary",
      size = "md",
      loading = false,
      leftIcon,
      rightIcon,
      fullWidth = false,
      disabled,
      className = "",
      children,
      ...props
    },
    ref,
  ) => {
    const isDisabled = disabled || loading;

    return (
      <button
        ref={ref}
        disabled={isDisabled}
        className={[
          "inline-flex items-center justify-center font-medium rounded-[var(--radius-md)] transition-colors duration-150",
          "focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2",
          "disabled:opacity-50 disabled:cursor-not-allowed",
          variantStyles[variant],
          sizeStyles[size],
          fullWidth ? "w-full" : "",
          className,
        ].join(" ")}
        {...props}
      >
        {loading ? (
          <svg
            className="animate-spin h-4 w-4"
            xmlns="http://www.w3.org/2000/svg"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M21 12a9 9 0 1 1-6.219-8.56" />
          </svg>
        ) : (
          <>
            {leftIcon && <span className="flex-shrink-0">{leftIcon}</span>}
            {children}
            {rightIcon && <span className="flex-shrink-0">{rightIcon}</span>}
          </>
        )}
      </button>
    );
  },
);

Button.displayName = "Button";
