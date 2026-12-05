# React + TypeScript Frontend: Codex Instructions

## Local development

From the repository root, start the existing services with `docker compose up -d --wait` (PostgreSQL, mock identity on 9000, JSON API on 8000, and the unchanged Jinja2 dashboard on 8080). Then run `cd frontend && npm install && npm run dev`. Open `http://127.0.0.1:5173`. `npm run build` produces static files in `frontend/dist`; serve that directory with a static host configured to return `index.html` for client routes. The backend's page-serving configuration has not been changed.

The frontend uses `/api` as its relative API gateway when `VITE_API_BASE_URL=` is empty. Vite removes that frontend-only prefix and forwards the original API paths to port 8000. Port 8080 serves HTML at overlapping routes such as `GET /policies`, so it cannot proxy these JSON calls without changing the backend. For a separate deployment, provide the same `/api` gateway or set `VITE_API_BASE_URL` to an API origin with CORS configured for the frontend.

## HCM integration

The host HCM should provide its verified role and bearer token to `AuthProvider` through its `initialAuth` prop. The handoff method (host application, URL handoff, or message passing) needs agreement with the HCM team. The token remains in memory and is never written to browser storage. Today's role cards select public mock development identities only; they are not a production authentication method. Credit managers choose a company; employees choose a company and registered employee. Product owners skip both selectors. The selectors use the mock-only `/dev/companies` and `/dev/employees` endpoints, so they require the backend's mock data mode. Only the selection metadata is kept in session storage; the API client constructs the existing development bearer token from it.

These files tell Codex how to build a new frontend for the HCM AI assistant. The backend runs at `http://127.0.0.1:8080` and the current pages are Jinja2 templates.

## Read in this order
1. `01_PROJECT_SETUP.md`: tools, folders, and how the app talks to the backend.
2. `02_DESIGN_SYSTEM.md`: colors, fonts, and spacing, based on `reference/sidebar_reference.png`.
3. `03_LAYOUT_AND_NAVIGATION.md`: the left sidebar with one "AI Assistant" tab that opens sub tabs.
4. `04_ROLE_SELECTION_AND_AUTH.md`: manual role picker now, real HCM tokens later. No login or sign-up pages.
5. `05_CHAT_PAGE.md`: the new Claude/ChatGPT-style chat page.
6. `06_EXISTING_PAGES.md`: My Credits, Policies, and Admin Settings stay as they are today.
7. `07_API_AND_STATE.md`: API client, error handling, and state.
8. `08_QA_AND_DONE.md`: tests, checks, and the final report.

## Golden rules (apply to every file)
- **Review first, build second.** Before writing any code, open the running app at `http://127.0.0.1:8080` and read the Jinja2 templates and backend routes. Copy what exists. Do not invent features, fields, or permissions.
- **Do not create login or sign-up pages.** The system will later be integrated into the real HCM, which sends bearer tokens and authorization.
- **Keep the existing backend API unchanged.** Only add new endpoints if something is truly missing, and report it.
- **Keep the old Jinja2 pages working** until the new frontend is approved.
- **Keep changes small and reviewable.** Commit after each numbered step.
- **The same URLs must work:** `/credits`, `/policies`, `/chat`, `/settings`.

## Folder layout
```
frontend/
  README.md
  reference/sidebar_reference.png
  instructions/        (these .md files)
  src/                 (React + TypeScript app, created by Codex)
```
