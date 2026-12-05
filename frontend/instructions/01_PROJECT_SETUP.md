# 01 Project Setup

## Step 0: Review the current app (required)
1. Run the backend and open `http://127.0.0.1:8080` in a browser.
2. Visit every page: role selection, My Credits, Policies, Chat, Admin Settings.
3. Read the Jinja2 templates and the route handlers behind them.
4. Write a short `docs/CURRENT_APP_NOTES.md` listing for each page: URL, what it shows, which API or form it calls, and which role can see it.
5. Do not start coding until this file exists.

## Tech stack
- Vite + React 18 + TypeScript (strict mode on).
- React Router for pages.
- Tailwind CSS for styling.
- `lucide-react` for icons (outline style, to match the reference image).
- `react-markdown` + `remark-gfm` for chat answers.
- Plain `fetch` in one small API client. Do not add Redux or other heavy state libraries.
- ESLint + Prettier with default settings.

## Folder structure inside `frontend/src`
```
app/            router, providers, layout
components/     shared UI (Button, Card, Spinner, EmptyState)
features/
  chat/         chat page and its components
  credits/      My Credits page
  policies/     Policies page
  settings/     Admin Settings page
  roles/        role selection page and role context
lib/            api client, auth context, helpers
styles/         tailwind and global styles
```

## Running and building
- Dev server on port 5173 with a proxy to `http://127.0.0.1:8080` for API calls, so there are no CORS problems.
- Put the backend URL in `.env` as `VITE_API_BASE_URL`. The default is an empty string, so the proxy is used.
- `npm run build` creates the production files. Document how to serve them (either by the backend as static files or separately) in `frontend/README.md`. Ask before changing how the backend serves pages.

## Definition of done for this step
- `npm run dev` shows a blank app with the sidebar placeholder.
- `npm run build` and `npm run lint` pass.
- `docs/CURRENT_APP_NOTES.md` is written.
