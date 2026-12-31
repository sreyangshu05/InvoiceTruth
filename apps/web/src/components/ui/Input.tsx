// Input Component
//
// Reusable input component with label, error state, and icon support using CSS variable design system.

import { forwardRef, useId, type InputHTMLAttributes } from "react";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  hint?: string;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
  fullWidth?: boolean;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  (
    { label, error, hint, leftIcon, rightIcon, fullWidth = false, className = "", id, ...props },
    ref,
  ) => {
    const generatedId = useId();
    const inputId = id ?? generatedId;
    const errorId = error ? `${inputId}-error` : undefined;
    const hintId = hint ? `${inputId}-hint` : undefined;

    return (
      <div className={fullWidth ? "w-full" : ""}>
        {label && (
          <label
            htmlFor={inputId}
            className="block text-[12px] font-semibold tracking-[0.04em] uppercase text-[var(--color-text-muted)] mb-1"
          >
            {label}
          </label>
        )}
        <div className="relative">
          {leftIcon && (
            <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-[var(--color-text-muted)]">
              {leftIcon}
            </div>
          )}
          <input
            ref={ref}
            id={inputId}
            className={[
              "block w-full rounded-[var(--radius-md)] border transition-colors duration-150",
              "placeholder:text-[var(--color-text-muted)]",
              "focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-0",
              "disabled:bg-[var(--color-surface-subtle)] disabled:text-[var(--color-text-muted)] disabled:cursor-not-allowed",
              "placeholder:text-[var(--color-text-muted)]",
              "pl-10 pr-10 py-2 text-sm",
              error
                ? "border-[var(--color-blocking-text)] text-[var(--color-blocking-text)] focus:border-[var(--color-blocking-text)] focus:ring-[var(--color-blocking-text)]"
                : "border-[var(--color-border)] focus:border-[var(--color-focus)] focus:ring-[var(--color-focus)]",
              className,
            ]
              .filter(Boolean)
              .join(" ")}
            aria-invalid={error ? "true" : "false"}
            aria-describedby={error ? errorId : hint ? hintId : undefined}
            {...props}
          />
          {rightIcon && (
            <div className="absolute inset-y-0 right-0 pr-3 flex items-center pointer-events-none text-[var(--color-text-muted)]">
              {rightIcon}
            </div>
          )}
        </div>
        {error && (
          <p id={errorId} className="mt-1.5 text-sm text-[var(--color-blocking-text)]" role="alert">
            {error}
          </p>
        )}
        {hint && !error && (
          <p id={hintId} className="mt-1.5 text-sm text-[var(--color-text-muted)]">
            {hint}
          </p>
        )}
      </div>
    );
  },
);

Input.displayName = "Input";
