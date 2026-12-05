# 05 Chat Page (Claude / ChatGPT style)

Route: `/chat`. Today it is only a card with a chat bot. Replace it with a full-height chat experience like Claude or ChatGPT. Step 0 first: open the current chat page and the chat API it calls, and keep using the same endpoint and request format.

## Layout
- The chat fills the whole main area (full height, no card around it).
- Center the content in a column about 760px wide on large screens.
- Three parts: message list (scrolls), composer (input) at the bottom, and a small "New chat" button at the top right.

## Empty state (before the first message)
- Show a friendly greeting in the middle, for example "How can I help with company policies today?".
- Show the composer in the **center of the page**, under the greeting, like Claude and ChatGPT.
- Under it, show 3 to 4 clickable example chips, for example:
  - "What is the probation period?"
  - "How many annual leaves do I get?"
  - "How is the late arrival charge calculated?"
  - "Which policies can you answer questions about?"
- Clicking a chip sends that question.
- After the first message is sent, the composer moves to the bottom and the message list appears.

## Composer (the input field)
- A large rounded box (radius 24px), white surface, soft shadow, light border that turns purple on focus.
- Multi-line `textarea` that grows with the text up to about 8 lines, then scrolls.
- Placeholder: "Ask anything about company policies...".
- **Send button:** a round purple button with an arrow-up icon, inside the box at the bottom right. Disabled when the text is empty or only spaces.
- **Enter** sends. **Shift+Enter** adds a new line.
- While the bot is answering, the send button changes into a **Stop** button that cancels the request.
- The input is focused automatically on page load and after each answer.
- Small hint text under the box, for example "The assistant can make mistakes. Check important details with HR."
- Do not use the browser "Please fill out this field" bubble. Just disable the button.

## Messages
- **User message:** right side, soft purple background bubble, rounded, max width about 75%.
- **Assistant message:** left side, no bubble, plain text on the page background (like ChatGPT), with a small assistant icon.
- Render assistant answers as Markdown (lists, bold, tables) with `react-markdown`. Tables scroll sideways on small screens.
- Under each assistant answer show:
  - **Sources** as small chips, for example "HR-POL-01 · Probation". Use whatever source information the backend returns. If it returns none, show nothing.
  - **Copy** button.
  - Thumbs up and thumbs down only if a feedback endpoint exists. If not, leave them out and note it in the final report.
- While waiting, show a typing indicator (three animated dots).
- If the backend supports streaming, show the answer as it arrives. If it does not, show the full answer at once. Do not fake streaming.
- Errors appear as a red-tinted assistant message with a **Retry** button.

## Scrolling
- Scroll to the newest message when a message is sent or arrives.
- If the user scrolls up, do not force them down. Show a small "Scroll to latest" button instead.

## History and follow-ups
- Keep the conversation in memory, and in `sessionStorage` so a page refresh keeps it. Clear it with **New chat**.
- With each new question, send the last **4 messages** (user and assistant) as history, each cut to 500 characters. History must be optional in the request so the backend still works without it. Check the current API to see if it already accepts history. If it does not, tell me in the report and send only the question for now.
- Do not store chat history on the server from the frontend.

## Fitting the app
- The page title is hidden on `/chat`.
- The sidebar stays visible on desktop. The chat works inside the main area on mobile with the drawer closed.
- Respect roles. Only roles that can use chat today can open it.

## Checks
- Empty state shows centered composer and chips. After sending, the composer moves to the bottom.
- Enter, Shift+Enter, Stop, Retry, Copy, and New chat all work.
- Long answers, tables, and 20+ messages scroll smoothly.
- Works at 375px, 768px, and 1440px widths.
