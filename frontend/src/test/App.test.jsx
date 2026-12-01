import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { SeverityBadge } from "../components/ui/SeverityBadge";
import { StatusBadge } from "../components/ui/StatusBadge";
import { LoginPage } from "../features/authentication/LoginPage";
import { useThemeStore } from "../core/theme/useThemeStore";

describe("SentinelX UI Components", () => {
  it("renders SeverityBadge with accessible label and text", () => {
    render(<SeverityBadge severity="critical" />);
    expect(screen.getByText("Critical")).toBeInTheDocument();
    expect(screen.getByLabelText("Severity: Critical")).toBeInTheDocument();
  });

  it("renders StatusBadge cleanly", () => {
    render(<StatusBadge status="FALSE_POSITIVE" />);
    expect(screen.getByText("FALSE POSITIVE")).toBeInTheDocument();
  });

  it("renders LoginPage with email, password, and Sign In button", () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    );
    expect(screen.getByLabelText("Email")).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign In" })).toBeInTheDocument();
  });

  it("updates theme mode in Zustand store and DOM attribute", () => {
    useThemeStore.getState().setMode("dark");
    expect(useThemeStore.getState().mode).toBe("dark");
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");

    useThemeStore.getState().setMode("light");
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
  });
});
