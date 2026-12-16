import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { RiskAlert, RiskDeskResponse } from "../api";
import { AlertBanner, AlertCard } from "./RiskDesk";

const alert = (severity: RiskAlert["severity"], title: string): RiskAlert => ({
  key: title,
  severity,
  label: "BACKTEST",
  title,
  message: "Because.",
  action: "Do not trade it.",
  first_seen_utc: "2026-12-16T11:00:00Z",
  last_seen_utc: "2026-12-16T11:00:00Z",
});

const desk = (alerts: RiskAlert[]): RiskDeskResponse => ({
  generated_at_utc: "2026-12-16T11:00:00Z",
  enabled: true,
  push_min_severity: "HIGH",
  notes: [],
  alerts,
});

describe("risk desk", () => {
  it("shows the banner only for high and critical alerts", () => {
    const { rerender, container } = render(
      <AlertBanner desk={desk([alert("MEDIUM", "Minor")])} onOpen={() => undefined} />,
    );
    expect(container).toBeEmptyDOMElement();
    rerender(
      <AlertBanner
        desk={desk([alert("CRITICAL", "Strategy is losing"), alert("HIGH", "Fill-ins blocked")])}
        onOpen={() => undefined}
      />,
    );
    expect(screen.getByRole("alert")).toHaveClass("alert-banner-critical");
    expect(screen.getByText(/2 critical \/ high alerts/)).toBeInTheDocument();
    expect(screen.getByText("Strategy is losing")).toBeInTheDocument();
  });

  it("states the severity in words and the action to take", () => {
    render(<AlertCard alert={alert("HIGH", "Fill-ins blocked")} zone="Asia/Kolkata" />);
    expect(screen.getByText("High")).toHaveClass("severity-high");
    expect(screen.getByText("Do this:")).toBeInTheDocument();
    expect(screen.getByText(/Do not trade it/)).toBeInTheDocument();
    expect(screen.getByText("BACKTEST")).toBeInTheDocument();
  });
});
