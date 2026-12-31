export type DecimalString = string;
export type IsoCurrencyCode = string;

export interface MoneyAmount {
  amount: DecimalString;
  currency: IsoCurrencyCode;
}
