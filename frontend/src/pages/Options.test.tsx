import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { screens, type OptionAccount } from "../api";
import { Options } from "./Options";

const empty: OptionAccount = {
  key: "world",
  capital: 2000000,
  margin_cap: 2000000,
  month_loss_limit: 200000,
  keep_rank: 0.65,
  rules: ["Sell a put."],
  backtest: null,
  account: null,
};

const open: OptionAccount = {
  ...empty,
  key: "plain",
  account: {
    opened: "2026-12-31",
    as_of: "2027-01-04",
    seen_at_utc: null,
    value: 2010000,
    total_pnl: 10000,
    total_pnl_pct: 0.5,
    month_pnl: 10000,
    halted: false,
    margin_used: 100000,
    contract_value: 700000,
    premium_received: 20000,
    from_time: 6000,
    from_moves: 5000,
    costs: 1000,
    closed: 0,
    won: 0,
  },
  positions: [
    {
      symbol: "SBIN.NS",
      kind: "put",
      strike: 1070,
      expiry: "2027-01-25",
      days_left: 21,
      lots: 1,
      shares: 750,
      entry_date: "2027-01-01",
      sold_at: 19.5,
      price: 12.1,
      live: false,
      estimate: false,
      future: 1085,
      loses_beyond: 1050.5,
      pnl: 5500,
      time_pnl: 3000,
      margin: 100000,
      rank: 0.97,
      reason: "ranked in the top 3%",
      no_price: 0,
      gap: null,
    },
  ],
  orders: [],
  fills: [],
  months: [{ month: "2027-01", pnl: 10000 }],
  shocks: [{ move_pct: -5, pnl: -30000, margin: 150000 }],
  all_wrong: { pnl: -30000, margin: 2100000, value: 1980000 },
  gap: null,
};

describe("options page", () => {
  afterEach(() => vi.restoreAllMocks());

  it("shows each account on its own, marked as paper", async () => {
    vi.spyOn(screens, "options").mockResolvedValue({ accounts: [open, empty] });
    render(<Options zone="Asia/Kolkata" />);
    expect(await screen.findByText("The four accounts so far")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "Paper trading" }));
    expect(screen.getByText("Put sold ↑")).toBeInTheDocument();
    expect(screen.getByText("below ₹1,050.50")).toBeInTheDocument();
    expect(screen.getByText(/some trades would have to close/)).toBeInTheDocument();
    expect(screen.getAllByText("PAPER").length).toBeGreaterThan(3);
    fireEvent.click(screen.getByRole("tab", { name: "WRT other" }));
    expect(screen.getByText(/Not open yet/)).toBeInTheDocument();
  });
});
