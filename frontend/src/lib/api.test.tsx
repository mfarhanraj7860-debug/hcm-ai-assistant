import { beforeEach, describe, expect, it, vi } from "vitest";
import { apiRequest } from "./api";
import { AuthProvider, setManualIdentity } from "./auth";
import { render } from "@testing-library/react";

function okResponse() {
  return {
    ok: true,
    status: 200,
    json: async () => ({ role: "employee" }),
  } as Response;
}

describe("API authentication", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(okResponse()));
  });

  it("sends an HCM bearer token when provided in memory", async () => {
    render(
      <AuthProvider
        initialAuth={{ role: "employee", bearerToken: "host-token" }}
      >
        <span>ready</span>
      </AuthProvider>,
    );
    await apiRequest("/me");
    expect(vi.mocked(fetch).mock.calls[0][1]?.headers).toMatchObject({
      Authorization: "Bearer host-token",
    });
  });

  it("uses the mock role token instead of an absent HCM token", async () => {
    setManualIdentity({ role: "employee" });
    await apiRequest("/me");
    expect(vi.mocked(fetch).mock.calls[0][1]?.headers).toMatchObject({
      Authorization: "Bearer employee",
    });
  });
});
