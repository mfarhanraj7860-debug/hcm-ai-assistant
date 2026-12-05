# React frontend completion report

Date: 2026-12-05

## Built by step

| Step | Result |
| --- | --- |
| 0 / 01 Project setup | Reviewed the running dashboard, Jinja2 templates, route handlers, and API. Wrote `docs/CURRENT_APP_NOTES.md`. Set up Vite, React 18, strict TypeScript, React Router, Tailwind, ESLint, and Prettier. |
| 02 Design system | Added cream and purple theme tokens, typography, focus styles, and shared button, card, table, field, spinner, empty, and error components. |
| 03 Layout | Added the responsive 260px sidebar, expandable AI Assistant group, active links, mobile drawer, role footer, keyboard controls, and route access screen. |
| 04 Roles and auth | Added a three-card role picker without passwords or account pages. Mock roles use the backend's existing development tokens. A role is checked through `GET /me` before navigation. Host HCM tokens can be passed to `AuthProvider` in memory. |
| 05 Chat | Added the full-height chat with centered empty composer, example prompts, Markdown, source chips, session history, Stop, Retry, Copy, New chat, and scroll handling. The existing `POST /chat/ask` request and response shapes are used. |
| 06 Existing pages | Rebuilt Credits, Policies, and the Settings placeholder with their existing data, forms, columns, role behavior, and messages. |
| 07 API and state | Centralized fetch, typed request/response models, friendly errors, timeouts, cancellation, bearer headers, page hooks, and role-scoped chat state. |
| 08 QA | Added Vitest and React Testing Library tests and ran browser checks below. |

## Files and folders

Added `frontend/package.json`, lockfile, Vite/TypeScript/Tailwind/PostCSS/ESLint/Prettier/Vitest configuration, `.env.example`, and `index.html`. Added application code under `frontend/src/app`, shared UI under `frontend/src/components`, feature pages and hooks under `frontend/src/features`, the API/auth/types under `frontend/src/lib`, styles under `frontend/src/styles`, and tests under `frontend/src`. Updated `frontend/README.md` with local running, production static serving, and HCM integration notes. No backend application or dashboard code was changed.

## Differences and backend limits

- The old app starts at `/login` with a fake-token password field and redirects to its Overview page. The new frontend starts at `/` with role cards and lands on `/chat`, per the new brief. No login, sign-up, registration, or password page exists in the React app.
- The old dashboard has separate Overview and Product Owner Companies pages. The specified React navigation contains only Credits, Policies, Chat, and Admin Settings; company registration and pool funding remain available in the old dashboard.
- Admin Settings is only a placeholder in the old app and is visible to all three roles. The React page preserves that. It has no data-loading, empty, or API-error state because there is no settings API or form.
- The API is on port 8000; port 8080 serves HTML at overlapping paths. Vite sends frontend requests through `/api`, removes that prefix, and proxies the unchanged JSON paths to 8000. This keeps direct React page loads working despite the setup instruction proposing 8080. No API route or response shape was changed.
- The backend supports the last four history messages, truncated to 500 characters, so follow-ups use it. It has no streaming or feedback endpoint; the new chat displays complete answers and omits thumbs controls. Streaming would require a stream-capable endpoint; thumbs controls would require a feedback endpoint and response contract.
- The role picker uses the public mock identity tokens as bearer headers because the JSON API requires them. A real HCM token replaces the mock value in memory. No token is written to localStorage or sessionStorage; only the selected role and chat messages are stored in sessionStorage.

## Automated checks

- `npm run lint`: passed.
- `npm run build`: passed.
- `npm run typecheck`: passed.
- `npm run test`: 10 tests passed across sidebar/role menu, API auth headers, and chat composer/error/history behavior. React Router emitted only its v7 future-flag notices.
- `npx prettier --check src vite.config.ts vitest.config.ts tailwind.config.js postcss.config.js`: passed.
- `git diff --check`: passed.

## Browser checks

| Check | Result |
| --- | --- |
| Fresh `/`, no account pages | Role picker appeared; no React login or sign-up route/component was found. |
| Each role and route access | Employee and Credit Manager had four sub tabs; Product Owner had Policies, Chat, Settings. Direct Product Owner `/credits` showed the access screen. Choices were verified by backend `GET /me`. |
| Sidebar | Collapsed after role choice; expanded and collapsed on click. Direct authenticated `/chat` opened with Chat highlighted. Enter, Space, Escape, and Tab navigation worked. Mobile drawer opened; hidden links were made inert when closed. |
| Chat layout and actions | Centered composer/chips before first message, bottom composer afterward. Enter, Stop, Retry, Copy, and New chat worked in the browser; Shift+Enter and disabled-empty Send passed component tests. |
| Required questions | Both probation phrasings returned the backend's “could not find” answer **without sources**. Policy-count question returned two policies with source chips. An annual-leave question returned 20 days with a page-1 source; “what about sick leave?” returned 10 days with a page-1 source. The probation result needs policy content/retrieval investigation in the backend. |
| Existing pages | Employee Credits, Policies, and Settings content matched the old dashboard in side-by-side browser review. Manager credits showed pool, register/assign forms, employees, and ledger; Manager and Product Owner policies showed upload/manage controls. Old Manager/Product Owner sessions were not switched during this review, so their live old-page comparisons remain unverified; route/template behavior was checked in source. No upload, activate, register, or credit assignment was submitted in QA. |
| Direct URLs | Fresh navigation to authenticated `/policies` and `/credits` loaded the React pages and their API data through the `/api` development proxy. |
| Widths | At 375, 768, and 1440px, chat rendered without horizontal page overflow; the 375px drawer and both desktop layouts were visually inspected. |
| Long conversation | 22 messages rendered in a 500px-high scroll container with 2123px scroll content; composer remained pinned below. |
| Old dashboard | `http://127.0.0.1:8080/credits` still rendered after the frontend changes. |

Live policy questions charged a net 10 mock credits to `employee-a1` and appended corresponding entries to the mock credit ledger; those test data changes were left uncommitted to preserve the append-only audit trail. The backend data was otherwise not edited.

## Run together

From the repository root, run `docker compose up -d --wait`. In a second terminal, run `cd frontend && npm install && npm run dev`, then open `http://127.0.0.1:5173`. The unchanged Jinja2 dashboard remains at `http://127.0.0.1:8080`. For a production build, run `cd frontend && npm run build` and serve `frontend/dist` with a fallback to `index.html` for client routes and a same-origin `/api` proxy that removes the prefix before forwarding to the JSON API.

## Open risks

The role cards and fake tokens are for mock development only; the HCM integration must supply verified roles and bearer tokens before production use. The old Manager/Product Owner pages were not live-compared, and production static hosting plus API gateway configuration has not been deployed or verified. The backend's probation answers currently lack supporting sources for the two required phrasings.
