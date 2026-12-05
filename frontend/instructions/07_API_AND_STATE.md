# 07 API Client and State

## API client: `src/lib/api.ts`
- One small wrapper around `fetch` used by every feature. Features never call `fetch` directly.
- Reads the base URL from `VITE_API_BASE_URL` (empty by default, so the dev proxy is used).
- Adds the `Authorization: Bearer <token>` header when `useAuth()` has a token (see file 04). Otherwise it follows what the current app does for manual roles.
- Sets JSON headers where the current API expects JSON.
- Supports cancelling (`AbortController`) so the chat Stop button works.
- Returns typed results. Define TypeScript types for every request and response in `src/lib/types.ts`, based on the real responses you saw while reviewing the current app.
- Turns errors into one shape: `{ status, message }`. Handle 401, 403, 404, 422, 500, and network failure with friendly messages.
- Adds a timeout (60 seconds for chat, 20 seconds for other calls) with a clear "took too long" message.

## State
- Use React state, context, and small custom hooks. No Redux or similar.
- Contexts: `AuthProvider` (role and token) and a small `SidebarProvider` (expanded state).
- Chat state lives inside the chat feature (messages, loading, error) with `sessionStorage` persistence.
- Page data uses simple hooks like `useCredits()` and `usePolicies()` that return `{ data, loading, error, reload }`.

## Rules
- Never store a bearer token in `localStorage` or `sessionStorage`. Memory only.
- Never log tokens, or full chat text in production logs.
- Escape or sanitize anything shown from the backend. Markdown in chat must not allow raw HTML.
- Keep the code typed: no `any` unless there is a comment explaining why.

## Environment
- `.env.example` lists `VITE_API_BASE_URL` and anything else needed.
- Document how to run the frontend and backend together in `frontend/README.md`.
