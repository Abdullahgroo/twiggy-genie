import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  post: vi.fn(),
  get: vi.fn(),
}));

vi.mock("../services/api", () => ({
  api: { post: mocks.post, get: mocks.get },
  TOKEN_KEY: "twiggy_token",
  getErrorMessage: (error) => error?.response?.data?.detail || error?.message || "Unexpected error",
}));

import { AuthProvider } from "../context/AuthContext";
import AuthPage from "../pages/AuthPage";
import ProtectedRoute from "../components/ProtectedRoute";

function renderWithAuth(ui, initialEntries = ["/login"]) {
  return render(
    <MemoryRouter initialEntries={initialEntries}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={ui} />
          <Route path="/register" element={<AuthPage mode="register" />} />
          <Route path="/private" element={<ProtectedRoute><p>Private account area</p></ProtectedRoute>} />
          <Route path="/genie" element={<p>Genie conversation</p>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}

describe("authentication and route protection", () => {
  beforeEach(() => {
    localStorage.clear();
    mocks.get.mockReset().mockResolvedValue({ data: { id: "u1", name: "Asha", profile: {} } });
    mocks.post.mockReset();
  });

  it("submits login, stores JWT, and navigates to the protected experience", async () => {
    mocks.post.mockResolvedValue({
      data: { token: "jwt-test-token", user: { id: "u1", name: "Asha", profile: {} } },
    });
    renderWithAuth(<AuthPage />);

    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "asha@example.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "goodpassword" } });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByText("Genie conversation")).toBeInTheDocument();
    expect(localStorage.getItem("twiggy_token")).toBe("jwt-test-token");
    expect(mocks.post).toHaveBeenCalledWith("/auth/login", {
      email: "asha@example.com",
      password: "goodpassword",
    });
  });

  it("registers the user with default dietary profile details", async () => {
    mocks.post.mockResolvedValue({
      data: { token: "new-token", user: { id: "u2", name: "Ravi", profile: {} } },
    });
    renderWithAuth(<AuthPage mode="register" />, ["/register"]);
    fireEvent.change(screen.getByLabelText("Your name"), { target: { value: "Ravi" } });
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "ravi@example.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "verysecure123" } });
    fireEvent.click(screen.getByRole("button", { name: /create my account/i }));

    await screen.findByText("Genie conversation");
    expect(mocks.post).toHaveBeenCalledWith("/auth/register", expect.objectContaining({
      name: "Ravi",
      profile: expect.objectContaining({ diet: "veg", default_budget: 500 }),
    }));
  });

  it("redirects unauthenticated visitors away from protected routes", async () => {
    mocks.get.mockRejectedValue(new Error("not signed in"));
    renderWithAuth(<AuthPage />, ["/private"]);
    await waitFor(() => expect(screen.getByRole("heading", { name: "Welcome back." })).toBeInTheDocument());
    expect(screen.queryByText("Private account area")).not.toBeInTheDocument();
  });
});

