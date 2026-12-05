import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider, setManualIdentity } from "../../lib/auth";
import { ChatPage } from "./ChatPage";

const answer = { answer: "Recovered answer", sources: [] };
function response(ok = true, status = 200) {
  return {
    ok,
    status,
    json: async () => (ok ? answer : { detail: "failure" }),
  } as Response;
}
function showChat() {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <ChatPage />
      </AuthProvider>
    </MemoryRouter>,
  );
}

describe("chat page", () => {
  beforeEach(() => {
    setManualIdentity({
      role: "employee",
      companyId: "company-a",
      employeeId: "employee-a1",
    });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response()));
  });

  it("disables empty Send, uses Enter to send, and keeps Shift+Enter as a newline", async () => {
    showChat();
    const input = screen.getByRole("textbox", { name: "Ask a question" });
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    fireEvent.change(input, { target: { value: "Question" } });
    fireEvent.keyDown(input, { key: "Enter", shiftKey: true });
    expect(fetch).not.toHaveBeenCalled();
    fireEvent.keyDown(input, { key: "Enter" });
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    expect(
      JSON.parse(vi.mocked(fetch).mock.calls[0][1]?.body as string),
    ).toEqual({ question: "Question" });
    expect(await screen.findByText("Recovered answer")).toBeInTheDocument();
  });

  it("shows an error and retries the same question", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(response(false, 500))
        .mockResolvedValueOnce(response()),
    );
    showChat();
    fireEvent.change(screen.getByRole("textbox", { name: "Ask a question" }), {
      target: { value: "Question" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "service could not complete",
    );
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("Recovered answer")).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it("sends only the last four history messages, cut to 500 characters", async () => {
    const seeded = Array.from({ length: 6 }, (_, index) => ({
      id: String(index),
      role: index % 2 ? "assistant" : "user",
      content: index === 5 ? "x".repeat(600) : `message-${index}`,
    }));
    sessionStorage.setItem(
      "hcm-chat-employee-company-a-employee-a1",
      JSON.stringify(seeded),
    );
    showChat();
    fireEvent.change(screen.getByRole("textbox", { name: "Ask a question" }), {
      target: { value: "Follow up" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const request = vi.mocked(fetch).mock.calls[0][1];
    const body = JSON.parse(request?.body as string) as {
      history: { content: string }[];
    };
    expect(body.history).toHaveLength(4);
    expect(body.history[0].content).toBe("message-2");
    expect(body.history[3].content).toHaveLength(500);
  });

  it("does not show another employee's saved conversation", () => {
    sessionStorage.setItem(
      "hcm-chat-employee-company-a-employee-a1",
      JSON.stringify([
        { id: "old", role: "user", content: "Employee A private question" },
      ]),
    );
    setManualIdentity({
      role: "employee",
      companyId: "company-b",
      employeeId: "employee-b1",
    });
    showChat();
    expect(
      screen.queryByText("Employee A private question"),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /How can I help/ }),
    ).toBeInTheDocument();
  });
});
