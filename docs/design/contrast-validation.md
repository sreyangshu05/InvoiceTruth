# InvoiceTruth Contrast Validation

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-010 - Colour System & Semantic Status Design  
**Status:** Token-level validation complete; rendered accessibility review pending  
**Date:** 2026-12-01

## 1. Method and thresholds

Ratios below were calculated from the proposed hex token values using the WCAG relative-luminance contrast ratio. Check criteria used:

- Normal text: at least **4.5:1**.
- Large text: at least **3:1**.
- Essential component boundaries/focus indicators and graphical data: at least **3:1** against the adjacent surface.
- Inactive/disabled components are exempt from the WCAG text contrast minimum, but the selected disabled text pairs exceed 4.5:1 for readability.

This is a reproducible token-pair check, not a claim that the product conforms to WCAG. It does not cover every rendered combination, opacity, image, hover/pressed/selected/focus state, browser zoom, user contrast setting, or assistive technology behavior.

## 2. Light-theme text and interaction pairs

| Foreground | Background | Ratio | Result |
|---|---|---:|---|
| Primary text `#17324D` | Canvas `#F5F7F8` | 12.22:1 | Pass |
| Primary text `#17324D` | Default surface `#FFFFFF` | 13.13:1 | Pass |
| Muted text `#526575` | Canvas `#F5F7F8` | 5.62:1 | Pass |
| Muted text `#526575` | Default surface `#FFFFFF` | 6.04:1 | Pass |
| Primary link/action teal `#006B64` | Surface `#FFFFFF` | 6.39:1 | Pass |
| Button text `#FFFFFF` | Primary `#006B64` | 6.39:1 | Pass |
| Button text `#FFFFFF` | Hover `#00564F` | 8.59:1 | Pass |
| Button text `#FFFFFF` | Pressed `#00443F` | 11.06:1 | Pass |
| Disabled text `#526575` | Disabled surface `#EDF2F4` | 5.35:1 | Pass; disabled state remains explicit |
| Warning text `#7A4B00` | Warning surface `#FFF3D6` | 6.72:1 | Pass |
| Blocking text `#9B2C2C` | Error surface `#FCE8E6` | 6.39:1 | Pass |
| Verified text `#24613B` | Verified surface `#E8F4EA` | 6.52:1 | Pass |
| Focus ring `#005FCC` | Canvas `#F5F7F8` | 5.57:1 | Pass |
| Control boundary `#7D8F9B` | Surface `#FFFFFF` | 3.35:1 | Pass for non-text boundary |

The differing primary/muted text results are both correct: `#F5F7F8` is the canvas pair and `#FFFFFF` is the default-surface pair. Use the ratio for the actual adjacent background; do not treat these as competing measurements of one pair.

## 3. Dark-theme text and interaction pairs

| Foreground | Background | Ratio | Result |
|---|---|---:|---|
| Primary text `#E7EEF3` | Surface `#17232D` | 13.63:1 | Pass |
| Muted text `#A7B8C5` | Surface `#17232D` | 7.84:1 | Pass |
| Primary link/action teal `#57C7BB` | Surface `#17232D` | 7.83:1 | Pass |
| Button text `#111A22` | Primary `#57C7BB` | 8.61:1 | Pass |
| Button text `#111A22` | Hover `#78D6CD` | 10.29:1 | Pass |
| Button text `#111A22` | Pressed `#3EA99D` | 6.17:1 | Pass |
| Disabled text `#A7B8C5` | Disabled surface `#202F3B` | 6.73:1 | Pass; disabled state remains explicit |
| Warning text `#F1C36D` | Warning surface `#483719` | 6.95:1 | Pass |
| Blocking text `#FF9A91` | Error surface `#4A2528` | 6.48:1 | Pass |
| Verified text `#8CD29D` | Verified surface `#1E3C2B` | 6.81:1 | Pass |
| Focus ring `#91C5FF` | Canvas `#111A22` | 9.74:1 | Pass |
| Control boundary `#718696` | Surface `#17232D` | 4.22:1 | Pass for non-text boundary |

## 4. Financial chart series

Each proposed series color is checked against the chart surface. Ratios exceed the 3:1 graphical-object threshold; chart labels/legends and table equivalents remain required.

| Series | Light on `#FFFFFF` | Ratio | Dark on `#17232D` | Ratio |
|---|---|---:|---|---:|
| 1 - Blue | `#245B8F` | 7.08:1 | `#83B9EE` | 7.71:1 |
| 2 - Teal | `#006B64` | 6.39:1 | `#57C7BB` | 7.83:1 |
| 3 - Purple | `#6B4E9B` | 6.59:1 | `#C2A8FF` | 7.86:1 |
| 4 - Orange | `#9A4F15` | 5.99:1 | `#F0A078` | 7.61:1 |
| 5 - Slate | `#526575` | 6.04:1 | `#A7B8C5` | 7.84:1 |

## 5. Limitations and required rendered checks

- Subtle separators `#D5DEE3` / `#3A4B58` are for grouping only; do not use them as the sole indicator of a control, focus, selection or data relationship.
- Test boundary colors on every actual surface and selected state. Test focus ring visibility on both sides of a focused control where applicable.
- Verify contrast for disabled, hover, active, selected, error, status, table-header and chart combinations in browser-rendered components.
- Retest after localization, opacity, gradients, user-selected themes or brand updates. Avoid alpha overlays on status text.
- User validation should confirm status distinctions without relying on color, especially Matched vs Verified and Verified vs Settled.
- Dark theme remains exploratory pending approval and full keyboard/screen-reader usability testing.

## 6. Related documents

- [Colour System](./color-system.md)
- [Status Colour Map](./status-colour-map.md)
- [Color Token JSON](./tokens/color-tokens.json)
- [Visual Review](./visual-review.md)

