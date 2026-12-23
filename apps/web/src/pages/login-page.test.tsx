import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { AuthProvider } from "@/context/auth-context";
import { LoginPage } from "@/pages/login-page";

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
  };
});

describe("LoginPage", () => {
  it("shows validation-ready form fields and recovery link", () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <LoginPage />
        </AuthProvider>
      </MemoryRouter>,
    );
    expect(screen.getByLabelText("Email")).toBeVisible();
    expect(screen.getByLabelText("Password")).toBeVisible();
    expect(
      screen.getByRole("link", { name: "Create an account" }),
    ).toBeVisible();
  });
});
