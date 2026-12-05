# 06 Existing Pages: Keep As Already Implemented

Pages: **My Credits** (`/credits`), **Policies** (`/policies`), **Admin Settings** (`/settings`).

## The rule
Rebuild these pages in React so they **look and behave exactly like the current Jinja2 pages**, with only the new look (colors, fonts, sidebar) from file 02. Do not add, remove, or rename features, fields, or buttons.

## How to do it (for each page)
1. Open the current page in the browser and take a screenshot for your own reference.
2. Read its template and its route handler. Write down:
   - what data it shows and where the data comes from,
   - every form, button, filter, table column, and message,
   - which roles can see it and which actions each role may use,
   - validation rules and error messages.
3. Rebuild it with the same data and the same API calls. If the page is rendered on the server with data inside the HTML (no API), ask whether to add a small JSON endpoint or write it in the report. Do not guess.
4. Compare your React page next to the old page. Fix differences in content and behaviour.

## Page notes
### My Credits (`/credits`)
- Same balances, usage lists, and actions as today.
- Keep any role-based behaviour (for example what a Credit Manager can do compared to an Employee).
- Keep number and date formatting the same.

### Policies (`/policies`)
- Same policy list, upload or manage actions, status information, and any search or filters as today.
- Keep how files are shown and what happens after an upload.

### Admin Settings (`/settings`)
- Same settings, same save behaviour, same validation.
- Visible only to the role or roles that see it today.

## Styling only
- Apply the cream background, purple accents, rounded cards, and typography from file 02.
- Use shared components: `Card`, `Button`, `Table`, `FormField`, `EmptyState`, `Spinner`.
- Each page needs a loading state, an empty state, and an error state with retry.
- Tables scroll sideways on small screens.

## Not allowed
- No new pages, no new tabs, no new settings.
- No change to API paths or response shapes.
- No login or sign-up screens.
