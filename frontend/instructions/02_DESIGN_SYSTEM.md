# 02 Design System

Match the look of `reference/sidebar_reference.png`: a warm, calm, light interface with purple accents and simple outline icons. Open the image and sample the real colors from it if the values below look slightly off.

## Colors (define as Tailwind theme tokens / CSS variables)
| Token | Approx. value | Use |
|---|---|---|
| `bg-app` | `#FDF7EC` (cream) | sidebar and page background |
| `surface` | `#FFFFFF` | cards, chat composer, modals |
| `ink` | `#1F1B2D` | main text, active nav label |
| `ink-muted` | `#5B5668` | inactive nav labels, secondary text |
| `accent` | `#7B4FB8` (purple) | icons, active states, send button |
| `accent-soft` | `#EFE7F8` | hover and selected backgrounds |
| `border` | `#E8E0D0` | dividers and card borders |
| `danger` | `#C0392B` | errors |
| `success` | `#2E7D5B` | success messages |

## Typography
- Use a clean sans-serif such as Inter (fallback: system-ui, sans-serif).
- Base size 15px for body, 14px for sidebar labels, 13px for small text.
- Headings are semibold, not extra bold.

## Shape and spacing
- Rounded corners: 12px for buttons and inputs, 16px to 24px for cards and the chat composer.
- Soft, light shadows only. No heavy borders.
- Spacing uses a 4px grid. Sidebar items have about 12px vertical padding.

## Icons
- Use outline icons, 20px, stroke 1.75, colored with `accent`.
- Active item: label in `ink` with medium weight, icon filled or darker purple.

## Behaviour
- Smooth 150ms transitions on hover and expand.
- Visible keyboard focus ring in `accent`.
- Support text zoom up to 200% without breaking the layout.
- Use sufficient contrast (WCAG AA) for all text.
