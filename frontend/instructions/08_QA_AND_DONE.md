# 08 QA and Definition of Done

## Automated checks
- `npm run lint`, `npm run build`, and `npm run typecheck` all pass with no errors.
- Unit tests (Vitest + React Testing Library) for:
  - Sidebar: starts with only "AI Assistant", expands to 4 sub tabs on click, collapses on second click, starts expanded on `/chat`.
  - Role-based menu: each role sees only the pages it sees today.
  - Auth layer: token is added to the request when present, and absent otherwise.
  - Chat composer: Enter sends, Shift+Enter makes a new line, empty text disables Send.
  - Chat page: shows an error with Retry on failure, and only sends the last 4 history messages.

## Manual checks (do and report each one)
1. Open `/` and see the role selection page. No login or sign-up page exists anywhere.
2. Pick each role and confirm the allowed pages match the old app.
3. The sidebar shows only "AI Assistant" at first. Clicking it shows My Credits, Policies, Chat, Admin Settings (as allowed for the role).
4. `/chat` shows a centered composer with example chips, and after sending the composer moves to the bottom.
5. Ask these and confirm sensible answers with sources:
   - "What is the probation period?"
   - "can you tell me what is the probation policy in this company for an employee?"
   - "how many policies can I know through you?"
   - Follow-up: "what about sick leave?" after a leave question.
6. Compare My Credits, Policies, and Admin Settings side by side with the old pages. Behaviour must match.
7. Try widths 375px, 768px, and 1440px.
8. Try keyboard only: Tab through the sidebar and chat, open and close the group, send a message.

## Done means
- All files in this folder were followed. Anything skipped is listed with a reason.
- The old Jinja2 pages still work.
- No change to backend API shapes, unless listed in the report.
- No login, sign-up, or token storage in the browser.

## Final report (Codex must write this at the end)
- Summary of what was built, by step.
- Files and folders added or changed.
- Differences found between the old pages and the new pages, if any.
- Features left out because the backend lacks support (for example streaming, feedback, history), and what would be needed.
- How to run the frontend and the backend together.
- Test results and any open risks.
