# BusinessPulse Visualization Specification

**Phase:** 15 — BusinessPulse: Financial Intelligence, Analytics, Reporting & Business Performance
**Prompt:** P15-038 — Financial Charts, Visualizations & Dashboard Widgets
**Status:** Design Specification
**Date:** 2026-12-16

---

## 1. Purpose and Scope

This specification defines the visualization components for BusinessPulse dashboards and reports. It covers chart types, interaction patterns, accessibility requirements, and data contracts between the frontend and the BusinessPulse API.

**Scope:**
- Dashboard widgets (KPI cards, charts, tables)
- Report visualizations (embedded charts, exportable images)
- Drill-down navigation from summary to detail
- Real-time and historical data display

**Out of Scope:**
- Backend API implementation (covered in P15-006 through P15-039)
- Data calculation logic (handled by services)
- Authentication/authorization (handled by platform)

---

## 2. Design Principles

### 2.1 Truthfulness
- Axis scales must start at zero for bar/area charts unless explicitly noted
- No truncated axes that exaggerate small differences
- Currency labels on all monetary values
- Period labels on all time-series charts

### 2.2 Clarity
- Consistent color palette across all charts
- Meaningful defaults (no "chart junk")
- Tooltips with exact values and context
- Loading and empty states

### 2.3 Accessibility
- WCAG 2.1 AA compliance
- Keyboard navigation for all interactive elements
- Screen reader announcements for dynamic updates
- High contrast mode support
- Color-blind safe palettes

### 2.4 Responsiveness
- Mobile-first breakpoints: 320px, 768px, 1024px, 1440px
- Charts reflow gracefully
- Touch-friendly interaction targets (min 44x44px)

---

## 3. Chart Type Specifications

### 3.1 Line Charts
**Use Cases:** Time-series trends, period comparisons, forecast vs actual

**Configuration:**
```typescript
interface LineChartConfig {
  type: 'line';
  data: TimeSeriesPoint[];
  xAxis: {
    type: 'time';
    format: 'MMM YYYY' | 'MMM DD' | 'YYYY';
    tickInterval: 'auto' | 'month' | 'quarter' | 'year';
  };
  yAxis: {
    type: 'linear' | 'log';
    currency?: string;
    unit?: string;
    min?: number;        // Must be 0 for monetary values
    max?: number;
    tickFormat: (value: number) => string;
  };
  series: LineSeries[];
  annotations?: Annotation[];
}

interface LineSeries {
  id: string;
  name: string;
  data: TimeSeriesPoint[];
  color: string;
  strokeWidth: 2 | 3;
  strokeDash?: number[];    // For forecast/confidence bands
  fillOpacity?: number;     // For area under line
  showPoints: boolean;
  pointRadius: 4;
}

interface TimeSeriesPoint {
  timestamp: string;        // ISO 8601
  value: number | null;     // null = missing data
  metadata?: Record<string, any>;
}
```

**Visual Rules:**
- Missing data: gap in line, not zero
- Confidence bands: semi-transparent fill (opacity 0.15-0.25)
- Forecast regions: dashed line + shaded confidence band
- Hover: vertical cursor + tooltip with all series values
- Legend: click to toggle series visibility

### 3.2 Bar Charts
**Use Cases:** Categorical comparisons, period-over-period, aging buckets

**Configuration:**
```typescript
interface BarChartConfig {
  type: 'bar' | 'horizontal_bar' | 'stacked_bar' | 'grouped_bar';
  data: BarDataPoint[];
  xAxis: {
    type: 'category';
    categories: string[];
    labelRotation?: 0 | 45 | 90;
  };
  yAxis: {
    type: 'linear';
    currency?: string;
    min: 0;                 // Always zero for bar charts
    tickFormat: (value: number) => string;
  };
  series: BarSeries[];
}

interface BarSeries {
  id: string;
  name: string;
  data: number[];
  color: string;
  borderRadius: 4;          // Rounded tops
}

interface BarDataPoint {
  category: string;
  values: Record<string, number>;
  metadata?: Record<string, any>;
}
```

**Visual Rules:**
- Y-axis always starts at 0
- Grouped bars: consistent gap between groups (20% of bar width)
- Stacked bars: consistent segment order, legend matches stack order
- Value labels: show on bars if space permits (>30px bar height)
- Horizontal bars: for long category names (>15 chars)

### 3.3 Area Charts
**Use Cases:** Cumulative metrics, composition over time, funnel progression

**Configuration:** Extends LineChartConfig
```typescript
interface AreaChartConfig extends LineChartConfig {
  type: 'area' | 'stacked_area' | 'percentage_area';
  normalizeTo100?: boolean;   // For percentage_area
}
```

**Visual Rules:**
- Stacked: consistent color order, semi-transparent (opacity 0.7)
- Percentage: y-axis 0-100%, labels as percentages
- Missing data: gap in area, not zero-filled

### 3.4 Bar Charts (Waterfall)
**Use Cases:** Cash flow bridges, P&L bridges, variance analysis

**Configuration:**
```typescript
interface WaterfallChartConfig {
  type: 'waterfall';
  data: WaterfallStep[];
  connectorLines: boolean;
  totalLabel: string;
}

interface WaterfallStep {
  id: string;
  label: string;
  value: number;           // Positive = increase, negative = decrease
  type: 'start' | 'change' | 'end' | 'subtotal';
  color?: string;          // Auto: green for +, red for -, blue for totals
}
```

**Visual Rules:**
- First bar: starts at baseline (left edge)
- Change bars: float from previous cumulative total
- Subtotals: extend from baseline, distinct color (blue)
- Final total: extends from baseline, bold label
- Connector lines: thin, dotted, between bar tops
- Colors: green for positive, red for negative, blue for totals/subtotals

### 3.5 Pie / Donut Charts
**Use Cases:** Composition, market share, category distribution (max 7 slices)

**Configuration:**
```typescript
interface DonutChartConfig {
  type: 'donut' | 'pie';
  data: DonutSlice[];
  innerRadius: 0.6;         // Donut only
  showLabels: boolean;
  labelFormat: 'value' | 'percentage' | 'both';
  showLegend: boolean;
}

interface DonutSlice {
  id: string;
  label: string;
  value: number;
  color: string;
}
```

**Visual Rules:**
- Max 7 slices; group rest as "Other"
- Donut preferred over pie (easier area comparison)
- Show absolute value + percentage on hover
- Center: total value + label
- Sort: descending by value
- Minimum slice angle: 8° (group smaller as "Other")

### 3.6 Tables
**Use Cases:** Detailed records, drill-down from charts, export-ready data

**Configuration:**
```typescript
interface TableConfig {
  columns: TableColumn[];
  data: Record<string, any>[];
  sortable: boolean;
  filterable: boolean;
  pagination: {
    pageSize: number;
    pageSizes: number[];
  };
  rowActions?: RowAction[];
  columnFormatting?: Record<string, ColumnFormatter>;
}

interface TableColumn {
  key: string;
  header: string;
  type: 'string' | 'number' | 'currency' | 'date' | 'percentage' | 'status' | 'link';
  width?: string;
  align: 'left' | 'center' | 'right';
  formatter?: (value: any, row: any) => string;
  sortable: boolean;
  filterable: boolean;
}
```

**Visual Rules:**
- Currency: right-aligned, locale-aware formatting
- Numbers: right-aligned, thousands separator
- Dates: locale-aware, relative time option (e.g., "2 days ago")
- Status: colored badges with icon
- Missing data: em dash (—) not empty string
- Sortable: click header, multi-column sort (shift+click)
- Row hover: subtle highlight
- Selected row: primary color border

### 3.7 Trend Indicators / KPI Cards
**Use Cases:** Dashboard headers, metric summaries

**Configuration:**
```typescript
interface KPICardConfig {
  title: string;
  value: number | string;
  format: 'currency' | 'number' | 'percentage' | 'raw';
  currency?: string;
  trend?: {
    value: number;           // Period-over-period change
    period: 'day' | 'week' | 'month' | 'quarter' | 'year';
    direction: 'up' | 'down' | 'neutral';
    isGood: boolean;         // Green if good, red if bad
  };
  sparkline?: {
    data: number[];
    type: 'line' | 'area';
    color: string;
  };
  status?: 'normal' | 'warning' | 'critical';
}
```

**Visual Rules:**
- Large value font (≥24px)
- Trend: arrow + percentage, color-coded (green/red)
- Sparkline: no axes, 60px height, same color as trend
- Status badge: top-right corner

### 3.8 Aging Distribution Charts
**Use Cases:** AR/AP aging, inventory aging, SLA compliance

**Configuration:**
```typescript
interface AgingChartConfig {
  type: 'aging_bar' | 'aging_stacked' | 'aging_heatmap';
  buckets: AgingBucket[];
  data: AgingDataPoint[];
}

interface AgingBucket {
  key: string;              // e.g., 'current', '1_30', '31_60', '61_90', '90_plus'
  label: string;            // 'Current', '1-30 days', '31-60 days', etc.
  color: string;            // Green → Yellow → Orange → Red gradient
  order: number;
}

interface AgingDataPoint {
  entityId: string;
  entityName: string;
  buckets: Record<string, number>;  // bucketKey -> amount
  total: number;
}
```

**Visual Rules:**
- Horizontal stacked bar per entity
- Gradient: Green (current) → Yellow (1-30) → Orange (31-60) → Red (61-90) → Dark Red (90+)
- Tooltip: exact amount per bucket
- Sort: by total descending, or by oldest bucket

---

## 4. Color System

### 4.1 Semantic Colors
```css
:root {
  /* Semantic */
  --color-success: #10B981;      /* Green-500 */
  --color-warning: #F59E0B;      /* Amber-500 */
  --color-danger: #EF4444;       /* Red-500 */
  --color-info: #3B82F6;         /* Blue-500 */
  --color-neutral: #6B7280;      /* Gray-500 */

  /* Chart Series (Color-blind safe - Okabe-Ito palette) */
  --chart-1: #0072B2;    /* Blue */
  --chart-2: #D55E00;    /* Vermillion */
  --chart-3: #009E73;    /* Bluish Green */
  --chart-4: #CC79A7;    /* Reddish Purple */
  --chart-5: #56B4E9;    /* Sky Blue */
  --chart-6: #E69F00;    /* Orange */
  --chart-7: #F0E442;    /* Yellow */
  --chart-8: #000000;    /* Black */

  /* Aging Gradient */
  --aging-current: #10B981;     /* Green-500 */
  --aging-1-30: #F59E0B;        /* Amber-500 */
  --aging-31-60: #F97316;       /* Orange-500 */
  --aging-61-90: #EF4444;       /* Red-500 */
  --aging-90-plus: #991B1B;     /* Red-900 */

  /* Waterfall */
  --waterfall-positive: #10B981;
  --waterfall-negative: #EF4444;
  --waterfall-total: #3B82F6;
}
```

### 4.2 Color-Blind Safe Series Order
1. Blue (`#0072B2`)
2. Vermillion (`#D55E00`)
2. Bluish Green (`#009E73`)
3. Reddish Purple (`#CC79A7`)
4. Sky Blue (`#56B4E9`)
5. Orange (`#E69F00`)
6. Yellow (`#F0E442`)
7. Black (`#000000`)

### 4.3 Usage Rules
- Never use red/green alone for status (add icons/text)
- Series order consistent across all charts in a dashboard
- Currency values: always show currency symbol/code
- Percentage charts: show % sign in labels/tooltips

---

## 5. Interaction Patterns

### 5.1 Tooltips
```typescript
interface TooltipConfig {
  trigger: 'hover' | 'click';
  position: 'top' | 'bottom' | 'left' | 'right' | 'auto';
  content: (datum: any, series: Series) => React.ReactNode;
  delay: number;           // ms before show
  hideDelay: number;       // ms before hide
  followCursor: boolean;
}
```

**Content Requirements:**
- Series name + color swatch
- Exact value (formatted)
- Period/timestamp
- Comparison: vs previous period, vs target (if available)
- Drill-down link (if available)

### 5.2 Drill-Down Navigation
```typescript
interface DrillDownConfig {
  enabled: boolean;
  target: 'dashboard' | 'report' | 'detail' | 'external';
  targetId?: string;
  params: Record<string, string>;  // Passed to target
  breadcrumb: boolean;
}
```

**Behavior:**
- Click on chart element → navigate to detail
- Breadcrumb trail: Dashboard → Category → Detail
- Preserve filters/context in URL
- Back button restores previous state

### 5.3 Cross-Filtering
- Click legend item → filter all charts on dashboard
- Brush selection on time-series → filter all charts to range
- Clear filters: prominent "Clear filters" button

### 5.4 Export
- Chart: PNG/SVG download
- Table: CSV/XLSX
- Dashboard: PDF report

---

## 6. Data Contracts

### 6.1 Chart Data API Response
```typescript
interface ChartDataResponse<T> {
  widgetId: string;
  widgetType: string;
  visualization: {
    type: 'line' | 'bar' | 'area' | 'donut' | 'waterfall' | 'table' | 'kpi' | 'aging';
    config: any;
    scale: 'linear' | 'log' | 'percentage';
  };
  data: {
    type: 'aggregation' | 'snapshot' | 'timeseries';
    series: any[];
    summary?: {
      total: number;
      avg: number;
      min: number;
      max: number;
      changePct?: number;
    };
  };
  period: {
    start: string;
    end: string;
  };
  currency: string;
  drillDown?: {
    dashboardId: string;
    filters: Record<string, string>;
  };
  asOf: string;
}
```

### 6.2 Missing Data Handling
```typescript
interface MissingDataIndicator {
  hasMissingData: boolean;
  missingPeriods: string[];      // ISO 8601 periods
  reason: 'no_data' | 'processing' | 'error' | 'not_applicable';
  partialData: boolean;
}
```

**Display:**
- Line charts: gap in line (not zero)
- Bar charts: striped pattern + "No data" label
- Tables: em dash (—) with tooltip "Data not available"
- KPI cards: "—" with "Data not available" tooltip

---

## 7. Responsive Breakpoints

| Breakpoint | Width | Chart Adjustments |
|------------|-------|-------------------|
| Mobile | < 768px | Stack widgets vertically; horizontal bars → vertical; legends bottom; tooltips full-width |
| Tablet | 768-1023px | 2-column grid; legends right; compact tooltips |
| Desktop | 1024-1439px | 3-4 column grid; legends right; full tooltips |
| Large | ≥1440px | 4+ column grid; side-by-side charts; expanded legends |

### Chart-Specific Adjustments
| Chart Type | Mobile | Desktop |
|------------|--------|---------|
| Line | Touch-friendly points; swipe to pan | Hover points; zoom on wheel |
| Bar | Horizontal bars; labels left | Vertical bars; labels bottom |
| Donut | Center total; legend below | Legend right; center total |
| Table | Horizontal scroll; sticky first col | Full width; sticky header |
| Waterfall | Horizontal scroll | Full width |

---

## 8. Accessibility Checklist

- [ ] All charts have text alternative (summary + data table)
- [ ] Color not sole conveyor of meaning
- [ ] Focus visible on all interactive elements
- [ ] Keyboard navigation: Tab → chart → series → data point
- [ ] Screen reader: chart title + summary + data table
- [ ] High contrast mode: verified
- [ ] Reduced motion: animations disabled
- [ ] Touch targets ≥ 44×44px
- [ ] Text contrast ≥ 4.5:1
- [ ] Language: `lang` attribute on chart container

---

## 8. Implementation Notes

### 8.1 Recommended Libraries
- **Charts:** Recharts, Chart.js, or D3.js (React/Vue/Svelte wrappers)
- **Tables:** TanStack Table, AG Grid
- **Export:** html2canvas + jsPDF (PDF), SheetJS (XLSX)

### 8.2 Performance
- Virtualize large tables (>100 rows)
- Debounce resize handlers (150ms)
- Memoize chart configs
- Lazy-load off-screen charts (IntersectionObserver)
- Web Workers for heavy data transformation

### 8.3 Testing
- Visual regression (Chromatic/Percy)
- Accessibility (axe-core)
- Cross-browser (Chrome, Firefox, Safari, Edge)
- Mobile (iOS Safari, Chrome Android)

---

## 9. Appendix: Chart Type Decision Matrix

| Question | Yes → Use | No → Consider |
|----------|-----------|---------------|
| Time-series? | Line / Area | Bar / Scatter |
| Compare categories? | Bar / Grouped Bar | Table |
| Part-to-whole? | Donut (≤7) / Stacked Bar | Treemap |
| Cumulative? | Area / Waterfall | Line |
| Distribution? | Histogram / Box Plot | Scatter |
| Composition over time? | Stacked Area / Stacked Bar | Line |
| Forecast with confidence? | Line + Confidence Band | - |
| Variance analysis? | Waterfall | Bar |
| Aging/buckets? | Horizontal Stacked Bar / Heatmap | Table |

---

*Document Version: 1.0*  
*Status: Ready for Implementation*  
*Next: Frontend component library implementation*