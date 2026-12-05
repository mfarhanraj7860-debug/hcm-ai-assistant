# 04 Role Selection and Auth (no login, no sign-up)

## What must NOT be built
- No login page, no sign-up page, no forgot-password page, no user registration, no password fields.
- No own user database or token creation in the frontend.

## Why
This system will be integrated into the real HCM later. The HCM will pass **bearer tokens and authorization** to the app. Today, a person picks a role by hand so the app can be tested.

## What to build now
### 1. Role selection page (first page)
- Step 0 first: open the current role selection page and copy how it works, its labels, and what happens after a choice (for example a cookie, a session value, or a query parameter).
- The page lets the person choose one of three roles, as it does today:
  - **Employee**
  - **Credit Manager**
  - **Product Owner**
- Show three clear cards or buttons, one per role, with a one-line description each. Use the existing wording where it exists.
- After a choice, store the role the same way the backend expects today, then go to the landing page.
- A **Switch role** link in the sidebar footer returns to this page.
- Do not call this "login". Call it "Select role" or whatever the current page says.

### 2. One place for auth: `src/lib/auth.ts`
Create a small auth layer so the real HCM can be connected later without touching other code:
```ts
type Role = 'employee' | 'credit_manager' | 'product_owner';

interface AuthContext {
  role: Role;
  bearerToken?: string;   // empty now, filled by the HCM later
}

getAuthContext(): AuthContext | null
setManualRole(role: Role): void      // used only by the role picker
clearAuthContext(): void
```
- Keep this in a React context (`AuthProvider`) with a `useAuth()` hook.
- Components never read cookies, storage, or tokens directly. They only use `useAuth()`.

### 3. API client behaviour
- If `bearerToken` exists, send `Authorization: Bearer <token>` on every API request.
- If it does not exist, send requests exactly as the current app does for manual roles (for example cookies or role headers). Check the current implementation first.
- On `401` or `403`, show a clear message ("You do not have access") and offer the Switch role action. Do not redirect to a login page.

## Preparing for HCM integration (comments only, no extra features)
- Add a short section in `frontend/README.md` called "HCM integration" explaining where a token would be read and given to `AuthProvider` (for example from a host app, URL handoff, or message passing, to be decided with the HCM team).
- Never store tokens in `localStorage`. Keep them in memory only.
- Never log tokens.

## Checks
- A fresh visit shows the role selection page.
- After choosing each role, the sidebar shows only the pages that role is allowed to use today.
- No page, route, or component named login, signin, signup, or register exists.
