// Dropzone Component
//
// File upload dropzone with drag & drop, click to select, and validation using CSS variable design system.

import { useRef, useState } from "react";

export interface DropzoneProps {
  onFilesSelected: (files: File[]) => void;
  accept?: string;
  maxFiles?: number;
  maxFileSize?: number; // in bytes
  multiple?: boolean;
  disabled?: boolean;
  className?: string;
}

function formatFileSize(bytes: number): string {
  if (bytes === 0) return "0 Bytes";
  const k = 1024;
  const sizes = ["Bytes", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
}

export function Dropzone({
  onFilesSelected,
  accept = ".csv,.ofx,.qif,.xml,.json",
  maxFiles = 1,
  maxFileSize = 10 * 1024 * 1024, // 10MB
  multiple = false,
  disabled = false,
  className = "",
}: DropzoneProps) {
  const [isDragActive, setIsDragActive] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const validateFiles = (files: FileList): File[] => {
    const validFiles: File[] = [];
    const errors: string[] = [];

    for (const file of Array.from(files)) {
      // Check file type
      const isAccepted = accept.split(",").some((type) => {
        const ext = type.trim().toLowerCase();
        if (ext.startsWith(".")) {
          return file.name.toLowerCase().endsWith(ext);
        }
        return file.type.match(ext.replace("*", ".*"));
      });

      if (!isAccepted) {
        errors.push(`${file.name}: File type not accepted`);
        continue;
      }

      // Check file size
      if (file.size > maxFileSize) {
        errors.push(`${file.name}: File size exceeds ${formatFileSize(maxFileSize)}`);
        continue;
      }

      validFiles.push(file);
    }

    if (errors.length > 0) {
      setError(errors.join("; "));
    } else {
      setError(null);
    }

    return validFiles;
  };

  const handleFiles = (files: FileList) => {
    const validFiles = validateFiles(files);
    if (validFiles.length > 0) {
      onFilesSelected(validFiles.slice(0, maxFiles));
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      handleFiles(e.target.files);
      e.target.value = ""; // Reset to allow same file selection
    }
  };

  return (
    <div className="relative">
      <input
        ref={inputRef}
        type="file"
        multiple={multiple}
        accept={accept}
        onChange={handleFileSelect}
        className="sr-only"
        disabled={disabled}
        aria-label="File upload"
      />
      <div
        className={[
          "relative border-2 border-dashed rounded-[var(--radius-md)] p-8 text-center transition-all duration-200",
          "bg-[var(--color-surface)]",
          isDragActive
            ? "border-[var(--color-focus)] bg-[var(--color-focus)]/5"
            : "border-[var(--color-border)] hover:border-[var(--color-focus)] hover:bg-[var(--color-surface-subtle)]",
          disabled && "opacity-50 cursor-not-allowed",
          className,
        ].join(" ")}
        onDragOver={(e) => {
          e.preventDefault();
          e.stopPropagation();
          if (!disabled) setIsDragActive(true);
        }}
        onDragLeave={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setIsDragActive(false);
        }}
        onDrop={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setIsDragActive(false);
          if (!disabled && e.dataTransfer.files.length > 0) {
            handleFiles(e.dataTransfer.files);
          }
        }}
        onClick={() => {
          if (!disabled) {
            inputRef.current?.click();
          }
        }}
        role="button"
        tabIndex={disabled ? -1 : 0}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            inputRef.current?.click();
          }
        }}
      >
        <div className="flex flex-col items-center gap-4">
          <div
            className={[
              "w-16 h-16 rounded-full flex items-center justify-center mx-auto",
              isDragActive
                ? "bg-[var(--color-focus)]/10 text-[var(--color-focus)]"
                : "bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]",
              "transition-colors",
            ].join(" ")}
          >
            <svg
              className="w-8 h-8"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" y1="3" x2="12" y2="15" />
            </svg>
          </div>

          <div className="text-center">
            <p className="text-lg font-medium text-[var(--color-text)]">
              {isDragActive ? "Drop files here" : "Drag & drop files here"}
            </p>
            <p className="text-sm text-[var(--color-text-muted)] mt-1">or click to browse</p>
            <p className="text-xs text-[var(--color-text-muted)] mt-2">
              Accepted: {accept} • Max size: {formatFileSize(maxFileSize)}
              {maxFiles > 1 ? ` • Max files: ${maxFiles}` : ""}
            </p>
          </div>

          {error && (
            <div
              className="mt-4 p-3 bg-[var(--color-blocking-surface)] border border-[var(--color-blocking-surface)] rounded-[var(--radius-md)] text-[var(--color-blocking-text)] text-sm"
              role="alert"
            >
              <div className="flex items-center gap-2">
                <svg
                  className="w-5 h-5 text-[var(--color-blocking-text)] flex-shrink-0"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                  strokeWidth="2"
                >
                  <circle cx="12" cy="12" r="10" />
                  <line x1="12" y1="8" x2="12" y2="12" />
                  <line x1="12" y1="16" x2="12.01" y2="16" />
                </svg>
                <span>{error}</span>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
