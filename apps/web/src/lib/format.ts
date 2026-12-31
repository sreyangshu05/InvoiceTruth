// Format Utilities
//
// Shared formatting utilities for currency, dates, numbers, etc.
// Uses the existing design system's formatting patterns.

export function formatCurrency(
  amount: string | number,
  currency: string = "USD",
  locale: string = "en-US",
): string {
  const num = typeof amount === "string" ? parseFloat(amount) : amount;
  if (isNaN(num)) return "—";

  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num);
}

export function formatNumber(
  value: string | number,
  locale: string = "en-US",
  options: Intl.NumberFormatOptions = {},
): string {
  const num = typeof value === "string" ? parseFloat(value) : value;
  if (isNaN(num)) return "—";

  return new Intl.NumberFormat(locale, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
    ...options,
  }).format(num);
}

export function formatPercentage(
  value: string | number,
  locale: string = "en-US",
  decimals: number = 1,
): string {
  const num = typeof value === "string" ? parseFloat(value) : value;
  if (isNaN(num)) return "—";

  return new Intl.NumberFormat(locale, {
    style: "percent",
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(num / 100);
}

export function formatDate(
  date: string | Date,
  locale: string = "en-US",
  options: Intl.DateTimeFormatOptions = {},
): string {
  const dateObj = typeof date === "string" ? new Date(date) : date;
  if (isNaN(dateObj.getTime())) return "—";

  return new Intl.DateTimeFormat(locale, {
    year: "numeric",
    month: "short",
    day: "numeric",
    ...options,
  }).format(dateObj);
}

export function formatDateTime(
  date: string | Date,
  locale: string = "en-US",
  options: Intl.DateTimeFormatOptions = {},
): string {
  const dateObj = typeof date === "string" ? new Date(date) : date;
  if (isNaN(dateObj.getTime())) return "—";

  return new Intl.DateTimeFormat(locale, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    ...options,
  }).format(dateObj);
}

export function formatRelativeTime(date: string | Date, locale: string = "en-US"): string {
  const dateObj = typeof date === "string" ? new Date(date) : date;
  if (isNaN(dateObj.getTime())) return "—";

  const now = new Date();
  const diffMs = now.getTime() - dateObj.getTime();
  const diffSec = Math.floor(diffMs / 1000);
  const diffMin = Math.floor(diffSec / 60);
  const diffHours = Math.floor(diffMin / 60);
  const diffDays = Math.floor(diffHours / 24);
  const relativeTime = new Intl.RelativeTimeFormat(locale, { numeric: "auto", style: "short" });

  if (diffSec < 60) return relativeTime.format(0, "second");
  if (diffMin < 60) return relativeTime.format(-diffMin, "minute");
  if (diffHours < 24) return relativeTime.format(-diffHours, "hour");
  if (diffDays < 7) return relativeTime.format(-diffDays, "day");
  if (diffDays < 30) return relativeTime.format(-Math.floor(diffDays / 7), "week");
  if (diffDays < 365) return relativeTime.format(-Math.floor(diffDays / 30), "month");
  return relativeTime.format(-Math.floor(diffDays / 365), "year");
}

export function formatShortDate(date: string | Date, locale: string = "en-US"): string {
  return formatDate(date, locale, { month: "short", day: "numeric", year: "2-digit" });
}

export function formatCompactNumber(value: string | number, locale: string = "en-US"): string {
  const num = typeof value === "string" ? parseFloat(value) : value;
  if (isNaN(num)) return "—";

  return new Intl.NumberFormat(locale, {
    notation: "compact",
    compactDisplay: "short",
    maximumFractionDigits: 1,
  }).format(num);
}

export function formatAccountNumber(accountNumber: string, visibleDigits: number = 4): string {
  if (!accountNumber) return "—";
  const cleaned = accountNumber.replace(/\s/g, "");
  if (cleaned.length <= visibleDigits) return cleaned;
  return "*".repeat(cleaned.length - visibleDigits) + cleaned.slice(-visibleDigits);
}

export function formatIban(iban: string): string {
  if (!iban) return "—";
  // Format IBAN in groups of 4
  return iban.replace(/(\w{4})/g, "$1 ").trim();
}

export function truncate(text: string, maxLength: number): string {
  if (!text) return "";
  if (text.length <= maxLength) return text;
  return text.slice(0, maxLength - 1) + "…";
}

export function slugify(text: string): string {
  return text
    .toLowerCase()
    .trim()
    .replace(/[^\w\s-]/g, "")
    .replace(/[\s_-]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

export function capitalizeFirst(text: string): string {
  if (!text) return "";
  return text.charAt(0).toUpperCase() + text.slice(1).toLowerCase();
}

export function titleCase(text: string): string {
  if (!text) return "";
  return text
    .toLowerCase()
    .split(" ")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}
