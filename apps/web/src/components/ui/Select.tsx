// Select Component
//
// Reusable select component with label, error state, and options using CSS variable design system.

import { forwardRef, useId, type SelectHTMLAttributes, type ChangeEvent } from "react";

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, "onChange"> {
  label?: string;
  error?: string;
  hint?: string;
  options: Array<{ value: string; label: string; disabled?: boolean }>;
  placeholder?: string;
  fullWidth?: boolean;
  onChange?: (value: string) => void;
}

export const Select = forwardRef<HTMLSelectElement, SelectProps>(
  (
    { label, error, hint, options, placeholder, fullWidth = false, id, onChange, ...restProps },
    ref,
  ) => {
    const generatedId = useId();
    const selectId = id ?? generatedId;
    const errorId = error ? `${selectId}-error` : undefined;
    const hintId = hint ? `${selectId}-hint` : undefined;

    const handleChange = (e: ChangeEvent<HTMLSelectElement>) => {
      onChange?.(e.target.value);
    };

    return (
      <div className={fullWidth ? "w-full" : ""}>
        {label && (
          <label
            htmlFor={id || selectId}
            className="block text-[12px] font-semibold tracking-[0.04em] uppercase text-[var(--color-text-muted)] mb-1"
          >
            {label}
          </label>
        )}
        <select
          ref={ref}
          id={selectId}
          className={[
            "block w-full rounded-[var(--radius-md)] border transition-colors duration-150",
            "focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-0",
            "disabled:bg-[var(--color-surface-subtle)] disabled:text-[var(--color-text-muted)] disabled:cursor-not-allowed",
            "appearance-none bg-[var(--color-surface)]",
            "pl-3 pr-10 py-2 text-sm",
            "bg-[var(--color-surface)]",
            "pr-10",
            "py-2 text-sm",
            "disabled:bg-[var(--color-surface-subtle)] disabled:text-[var(--color-text-muted)] disabled:cursor-not-allowed",
            error
              ? "border-[var(--color-blocking-text)] text-[var(--color-blocking-text)] focus:border-[var(--color-blocking-text)] focus:ring-[var(--color-blocking-text)]"
              : "border-[var(--color-border)] focus:border-[var(--color-focus)] focus:ring-[var(--color-focus)]",
          ].join(" ")}
          aria-invalid={error ? "true" : "false"}
          aria-describedby={error ? errorId : hint ? hintId : undefined}
          onChange={handleChange}
          {...restProps}
        >
          {placeholder && (
            <option value="" disabled>
              {placeholder}
            </option>
          )}
          {options.map((option) => (
            <option key={option.value} value={option.value} disabled={option.disabled}>
              {option.label}
            </option>
          ))}
        </select>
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

Select.displayName = "Select";
