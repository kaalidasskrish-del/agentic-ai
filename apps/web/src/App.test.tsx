import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import App from "./App";

vi.mock("@/lib/api", async () => {
  class ApiError extends Error {
    constructor(
      readonly code: string,
      message: string,
      readonly status: number,
    ) {
      super(message);
    }
  }
  return {
    ApiError,
    authApi: {
      me: vi
        .fn()
        .mockRejectedValue(new ApiError("unauthenticated", "No session", 401)),
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
  },
  workspaceApi: { list: vi.fn() },
  projectApi: { list: vi.fn() },
  };
});

describe("App", () => {
  it("redirects unauthenticated visitors to sign in", async () => {
    window.history.pushState({}, "", "/login");
    render(<App />);
    expect(
      await screen.findByRole("heading", { name: "Sign in" }),
    ).toBeVisible();
  });
});
