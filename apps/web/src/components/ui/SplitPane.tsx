// SplitPane Component
//
// Resizable split pane for side-by-side layouts using CSS variable design system.

import { useCallback, useState, useRef, useEffect } from "react";

export interface SplitPaneProps {
  split?: "vertical" | "horizontal";
  defaultSize?: number;
  minSize?: number;
  maxSize?: number;
  children: React.ReactNode;
  onChange?: (size: number) => void;
}

export function SplitPane({
  defaultSize = 50,
  minSize = 10,
  maxSize = 90,
  children,
  onChange,
}: SplitPaneProps) {
  const [size, setSize] = useState(defaultSize);
  const [isDragging, setIsDragging] = useState(false);
  const paneRef = useRef<HTMLDivElement>(null);
  const dragStartRef = useRef({ x: 0, size: 0 });

  const handleMouseDown = (e: React.MouseEvent) => {
    setIsDragging(true);
    dragStartRef.current = {
      x: e.clientX,
      size,
    };
    document.body.style.cursor = "col-resize";
    document.body.style.userSelect = "none";
  };

  const handleMouseMove = useCallback(
    (e: MouseEvent) => {
      if (!isDragging) return;

      const { x, size: startSize } = dragStartRef.current;
      const delta = e.clientX - x;

      const containerWidth = paneRef.current?.parentElement?.clientWidth || 0;
      if (containerWidth === 0) return;

      const deltaPercent = (delta / containerWidth) * 100;
      const newSize = Math.max(minSize, Math.min(maxSize, startSize + deltaPercent));

      setSize(newSize);
    },
    [isDragging, minSize, maxSize],
  );

  const handleMouseUp = useCallback(() => {
    if (isDragging) {
      setIsDragging(false);
      document.body.style.cursor = "";
      document.body.style.userSelect = "";
      onChange?.(size);
    }
  }, [isDragging, onChange, size]);

  useEffect(() => {
    if (isDragging) {
      window.addEventListener("mousemove", handleMouseMove);
      window.addEventListener("mouseup", handleMouseUp);
    }
    return () => {
      window.removeEventListener("mousemove", handleMouseMove);
      window.removeEventListener("mouseup", handleMouseUp);
    };
  }, [handleMouseMove, handleMouseUp, isDragging]);

  return (
    <div className="flex h-full w-full" ref={paneRef}>
      <div
        className={[
          "flex flex-col overflow-hidden transition-all duration-200",
          "bg-[var(--color-surface)]",
        ].join(" ")}
        style={{
          flex: `0 0 ${size}%`,
          minWidth: `${minSize}%`,
          maxWidth: `${maxSize}%`,
        }}
      >
        {children}
      </div>
      <div
        className={[
          "w-1 flex-shrink-0 cursor-col-resize select-none",
          "bg-[var(--color-border)] hover:bg-[var(--color-border-control)] transition-colors",
          "flex items-center justify-center",
        ].join(" ")}
        onMouseDown={handleMouseDown}
        role="separator"
        aria-orientation="vertical"
        aria-label="Resize panel"
      >
        <div className="w-px h-8 bg-[var(--color-border)]" />
      </div>
      <div
        className={[
          "flex-1 flex flex-col overflow-hidden transition-all duration-200",
          "bg-[var(--color-surface)]",
        ].join(" ")}
      >
        {/* Right pane content would be passed as second child or via context */}
      </div>
    </div>
  );
}

// Improved version with two explicit panes
export interface SplitPaneTwoProps {
  defaultSize?: number;
  minSize?: number;
  maxSize?: number;
  first: React.ReactNode;
  second: React.ReactNode;
}

export function SplitPaneTwo({
  defaultSize = 50,
  minSize = 10,
  maxSize = 90,
  first,
  second,
}: SplitPaneTwoProps) {
  const [size, setSize] = useState(defaultSize);

  const handleMouseDown = (e: React.MouseEvent) => {
    e.preventDefault();
    document.body.style.cursor = "col-resize";
    document.body.style.userSelect = "none";
    const startX = e.clientX;
    const startSize = size;

    const handleMouseMove = (moveEvent: MouseEvent) => {
      const delta = moveEvent.clientX - startX;

      const container = document.querySelector("[data-split-pane]");
      if (!container) return;

      const containerWidth = container.clientWidth;
      const deltaPercent = (delta / containerWidth) * 100;
      const newSize = Math.max(minSize, Math.min(maxSize, startSize + deltaPercent));

      setSize(newSize);
    };

    const handleMouseUp = () => {
      document.body.style.cursor = "";
      document.body.style.userSelect = "";
      window.removeEventListener("mousemove", handleMouseMove);
    };

    window.addEventListener("mousemove", handleMouseMove);
    window.addEventListener("mouseup", handleMouseUp, { once: true });
  };

  // We need a wrapper div with data attribute for the container width calculation
  return (
    <div className="flex h-full w-full" data-split-pane>
      <div
        className="flex flex-col overflow-hidden transition-all duration-200 bg-[var(--color-surface)]"
        style={{
          flex: `0 0 ${size}%`,
          minWidth: `${minSize}%`,
          maxWidth: `${maxSize}%`,
        }}
      >
        {first}
      </div>
      <div
        className={[
          "w-1 flex-shrink-0 cursor-col-resize select-none",
          "bg-[var(--color-border)] hover:bg-[var(--color-border-control)] transition-colors",
          "flex items-center justify-center",
        ].join(" ")}
        onMouseDown={handleMouseDown}
        role="separator"
        aria-orientation="vertical"
        aria-label="Resize panel"
      >
        <div className="w-px h-8 bg-[var(--color-border)] mx-auto" />
      </div>
      <div className="flex-1 flex flex-col overflow-hidden bg-[var(--color-surface)]">{second}</div>
    </div>
  );
}
