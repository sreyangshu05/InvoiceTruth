import React from 'react';

export interface CurrencyTotal {
  currency: string;
  amount: string;
  baseAmount?: string;
}

interface MultiCurrencySummaryWidgetProps {
  title?: string;
  baseCurrency: string;
  consolidatedTotal: string;
  breakdown: CurrencyTotal[];
}

export const MultiCurrencySummaryWidget: React.FC<MultiCurrencySummaryWidgetProps> = ({
  title = 'Multi-Currency Summary',
  baseCurrency,
  consolidatedTotal,
  breakdown,
}) => {
  return (
    <section aria-label={title}>
      <h3>{title}</h3>
      <p>
        <strong>Consolidated ({baseCurrency}):</strong> {consolidatedTotal}
      </p>
      <table>
        <thead>
          <tr>
            <th>Currency</th>
            <th>Original Amount</th>
            <th>{baseCurrency} Equivalent</th>
          </tr>
        </thead>
        <tbody>
          {breakdown.map((row) => (
            <tr key={row.currency}>
              <td>{row.currency}</td>
              <td>{row.amount}</td>
              <td>{row.baseAmount ?? '-'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
};
