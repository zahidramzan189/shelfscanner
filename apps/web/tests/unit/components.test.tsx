import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PasswordStrength } from "@/features/auth/PasswordStrength";
import { ErrorState, EmptyState, Pagination } from "@/components/ui/States";
import { Field } from "@/components/ui/Field";
import { Markdown } from "@/features/assistant/Markdown";
import { BookCover } from "@/components/books/BookCover";
import { ApiError } from "@/lib/api";

describe("PasswordStrength", () => {
  it("shows unmet requirements, then all met", () => {
    const { rerender } = render(<PasswordStrength password="abc" />);
    expect(screen.getByText("Too weak")).toBeInTheDocument();
    rerender(<PasswordStrength password="Str0ng-Passphrase!" />);
    expect(screen.getAllByText("(met)")).toHaveLength(3);
  });
});

describe("Field", () => {
  it("links the error message for screen readers", () => {
    render(<Field label="Email" error="Enter a valid email address." />);
    const input = screen.getByLabelText("Email");
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(input.getAttribute("aria-describedby")).toContain("-err");
    expect(screen.getByRole("alert")).toHaveTextContent("Enter a valid email address.");
  });
});

describe("States", () => {
  it("renders API error messages and retries", async () => {
    const retry = vi.fn();
    render(<ErrorState error={new ApiError(500, "internal_error", "An unexpected error occurred")} onRetry={retry} />);
    expect(screen.getByRole("alert")).toHaveTextContent("An unexpected error occurred");
    await userEvent.click(screen.getByRole("button", { name: /retry/i }));
    expect(retry).toHaveBeenCalled();
  });
  it("explains network failures", () => {
    render(<ErrorState error={new TypeError("Failed to fetch")} />);
    expect(screen.getByRole("alert")).toHaveTextContent(/can't reach the server/i);
  });
  it("renders an empty state with an action", () => {
    render(<EmptyState title="No scans yet" action={<button>Scan a book</button>} />);
    expect(screen.getByText("No scans yet")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Scan a book" })).toBeInTheDocument();
  });
  it("paginates and disables bounds", async () => {
    const onPage = vi.fn();
    render(<Pagination page={1} size={10} total={25} onPage={onPage} />);
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(onPage).toHaveBeenCalledWith(2);
  });
});

describe("Markdown", () => {
  it("renders lists and bold without injecting HTML", () => {
    const { container } = render(<Markdown text={"Picks:\n- **Dune** by Frank Herbert\n- <img src=x onerror=alert(1)>"} />);
    expect(container.querySelectorAll("li")).toHaveLength(2);
    expect(container.querySelector("strong")).toHaveTextContent("Dune");
    expect(container.querySelector("img")).toBeNull();
  });
});

describe("BookCover", () => {
  it("uses the cover image when available, otherwise a typographic cover", () => {
    const { rerender } = render(<BookCover book={{ title: "Dune", authors: [{ name: "Frank Herbert" }], cover_url: "/c.jpg", thumbnail_url: null }} />);
    expect(screen.getByAltText("Cover of Dune")).toHaveAttribute("src", "/c.jpg");
    rerender(<BookCover book={{ title: "Dune", authors: [{ name: "Frank Herbert" }], cover_url: null, thumbnail_url: null }} />);
    expect(screen.getByText("Frank Herbert")).toBeInTheDocument();
  });
});

describe("Login page", () => {
  beforeEach(() => vi.restoreAllMocks());
  it("validates empty input, then shows the server's error", async () => {
    vi.doMock("@/lib/auth", () => ({ useAuth: () => ({ setUser: vi.fn() }) }));
    const { default: LoginPage } = await import("@/app/(auth)/login/page");
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ error: { code: "invalid_credentials", message: "Invalid email/username or password" } }), { status: 401 }),
    );
    render(<LoginPage />);
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(screen.getByRole("alert")).toHaveTextContent(/enter your email or username/i);
    await userEvent.type(screen.getByLabelText("Email or username"), "reader");
    await userEvent.type(screen.getByLabelText("Password"), "wrong");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Invalid email/username or password"));
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/auth/login", expect.objectContaining({ method: "POST" }));
  });
});
