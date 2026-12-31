// Toast Component
//
// Toast notifications with animations and auto-dismiss.
// Uses CSS variable design system (like DashboardPage.tsx)

import { useEffect, useState, useCallback, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { IconCheckCircle, IconXCircle, IconAlertCircle, IconInfoCircle } from "@/components/icons";
import { ToastContext, type ToastType } from "@/components/feedback/toastContext";

export type { ToastType } from "@/components/feedback/toastContext";

export interface ToastProps {
  message: string;
  type: ToastType;
  onClose: () => void;
  duration?: number;
}

const typeStyles: Record<ToastType, string> = {
  success:
    "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)] border-[var(--color-verified-surface)]",
  error:
    "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)] border-[var(--color-blocking-surface)]",
  warning:
    "bg-[var(--color-warning-surface)] text-[var(--color-warning-text)] border-[var(--color-warning-surface)]",
  info: "bg-[var(--color-focus)]/10 text-[var(--color-focus)] border-[var(--color-focus)]",
};

const typeIcons: Record<ToastType, typeof IconCheckCircle> = {
  success: IconCheckCircle,
  error: IconXCircle,
  warning: IconAlertCircle,
  info: IconInfoCircle,
};

export function Toast({ message, type, onClose, duration = 5000 }: ToastProps) {
  const [isVisible, setIsVisible] = useState(true);
  const [isExiting, setIsExiting] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => {
      setIsExiting(true);
      setTimeout(() => {
        setIsVisible(false);
        onClose();
      }, 200);
    }, duration);

    return () => clearTimeout(timer);
  }, [duration, onClose]);

  if (!isVisible) return null;

  const IconComponent = typeIcons[type];

  return createPortal(
    <div
      className={[
        "fixed bottom-4 right-4 z-50 w-full max-w-sm",
        "animate-in slide-in-from-right duration-200",
        isExiting && "animate-out fade-out duration-200",
      ].join(" ")}
      role="alert"
      aria-live="polite"
    >
      <div
        className={[
          "flex items-start gap-3 p-4 rounded-[var(--radius-md)] border shadow-lg shadow-black/5",
          typeStyles[type],
        ].join(" ")}
      >
        <div className="flex-shrink-0 mt-0.5">
          <IconComponent className="w-5 h-5" />
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium">{message}</p>
        </div>
        <button
          onClick={() => {
            setIsExiting(true);
            setTimeout(() => setIsVisible(false), 200);
          }}
          className="flex-shrink-0 p-1 text-[var(--color-text-muted)] hover:text-[var(--color-text)] rounded-[var(--radius-sm)] hover:bg-[var(--color-surface-subtle)] transition-colors"
          aria-label="Dismiss"
        >
          <svg
            className="w-5 h-5"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <line x1="18" y1="6" x2="6" y2="18" />
            <line x1="6" y1="6" x2="18" y2="18" />
          </svg>
        </button>
      </div>
    </div>,
    document.body,
  );
}

// Toast container for managing multiple toasts
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Array<{ id: number; message: string; type: ToastType }>>([]);

  const showToast = useCallback((message: string, type: ToastType, duration = 5000) => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, duration + 200);
  }, []);

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2">
        {toasts.map((toast) => (
          <Toast
            key={toast.id}
            message={toast.message}
            type={toast.type}
            onClose={() => setToasts((prev) => prev.filter((t) => t.id !== toast.id))}
          />
        ))}
      </div>
    </ToastContext.Provider>
  );
}
