# 03 Layout and Navigation

## App layout
- Left sidebar (fixed, about 260px wide, cream background) and a main content area on the right.
- The sidebar looks like `reference/sidebar_reference.png`: icon on the left, label on the right, plenty of vertical space.
- The role being used (Employee, Credit Manager, Product Owner) is shown at the bottom of the sidebar with a "Switch role" link (see file 04).

## Sidebar: one tab first, sub tabs on click
At first load the sidebar shows **only one tab**: **AI Assistant** (with an icon such as `Sparkles`) and a small chevron on the right.

Clicking **AI Assistant** expands it and shows the sub tabs under it, slightly indented:

| Sub tab | Route | Icon (lucide-react) |
|---|---|---|
| My Credits | `/credits` | `Coins` or `Wallet` |
| Policies | `/policies` | `FileText` |
| Chat | `/chat` | `MessageCircle` |
| Admin Settings | `/settings` | `Settings` |

Clicking **AI Assistant** again collapses the sub tabs.

## Behaviour rules
- Default state is collapsed. Exception: if the current URL is one of the four sub tab routes (for example the user opens `/chat` directly), the group starts expanded and that sub tab is highlighted.
- Opening the group does not navigate by itself. It only expands. The user then picks a sub tab.
- Only the active sub tab is highlighted (label in `ink`, soft purple background).
- Animate expand and collapse (height and chevron rotation, about 150ms).
- Remember the expanded or collapsed state while the user navigates.
- **Roles:** show only the sub tabs the selected role can see today. Check the current app to see which role sees which page (for example, Admin Settings may be only for the Product Owner, My Credits for others). Copy these rules exactly. Do not invent new permissions.
- If a role cannot see a page and types its URL, show a friendly "You do not have access to this page" screen. Do not crash or show a blank page.
- Default landing page after choosing a role: `/chat`, unless the current app does something different. Follow the current app.

## Accessibility
- The AI Assistant button uses `aria-expanded` and `aria-controls`.
- The sub tab list is a `nav` with a clear label. Items are links with `aria-current="page"` for the active one.
- Fully usable with keyboard only (Tab, Enter, Space, Esc to collapse).

## Small screens
- Under 768px, the sidebar becomes a slide-in drawer opened by a menu button in a top bar.
- Selecting a sub tab closes the drawer.

## Page title area
- Each page shows a simple title at the top of the main area (My Credits, Policies, Chat, Admin Settings). The chat page may hide the title to give more room (see file 05).
