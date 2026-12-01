import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { SeverityBadge } from "../components/ui/SeverityBadge";
import { StatusBadge } from "../components/ui/StatusBadge";
import { SpeedometerGauge } from "../components/charts/SpeedometerGauge";
import { TopHeadlinesWidget, WeatherWidget } from "../components/ui/BriefingWidgets";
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

  it("renders SpeedometerGauge, WeatherWidget, and TopHeadlinesWidget", () => {
    render(
      <>
        <SpeedometerGauge label="Threat Risk Index" value={42} max={100} unit=" pts" />
        <WeatherWidget
          weather={{ city: "New Delhi", temperature_c: 24, condition: "Clear Sky", wind_kmh: 10, humidity_pct: 45 }}
        />
        <TopHeadlinesWidget
          headlines={[{ rank: 1, title: "Headline One", source: "CISA", category: "Security" }]}
        />
      </>
    );
    expect(screen.getByText("Threat Risk Index")).toBeInTheDocument();
    expect(screen.getByText("New Delhi")).toBeInTheDocument();
    expect(screen.getByText("Headline One")).toBeInTheDocument();
  });
});
