const DECIMAL_PATTERN = /^-?\d+(\.\d{1,4})?$/;

export function isDecimalString(value: string): boolean {
  return DECIMAL_PATTERN.test(value);
}

export function assertDecimalString(value: string): string {
  if (!isDecimalString(value)) {
    throw new Error("Amount must be an exact decimal string");
  }
  return value;
}
