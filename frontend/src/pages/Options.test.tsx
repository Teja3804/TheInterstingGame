import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { screens, type NiftyOptions, type OptionAccount } from "../api";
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

const nifty: NiftyOptions = {
  capital: 5000000,
  margin_cap: 3000000,
  lots: 15,
  lot_size: 65,
  sell_from: 1,
  keep_from: 0.8,
  rules: ["We sell if D is 1 or more."],
  backtest: null,
  account: {
    opened: "2027-01-01",
    as_of: "2027-01-04",
    as_of_time: "15:25",
    checked_at_utc: "2027-01-04T10:00:00Z",
    value: 5001200,
    total_pnl: 1200,
    total_pnl_pct: 0.02,
    month_pnl: 1200,
    day_pnl: 1200,
    margin_used: 2600000,
    costs: 2500,
    closed: 0,
    won: 0,
  },
  index: 25310,
  next_sale: { date: "2027-01-11", time: "15:20", expiry: "2027-01-12" },
  open: {
    expiry: "2027-01-05",
    opened: "2027-01-04",
    gauge: 1.31,
    centre: 25305,
    shift_low: 25155,
    shift_high: 25455,
    lots: 15,
    legs: [
      { kind: "put", strike: 24550, shares: 975, entry: 6, price: 5, pnl: -975 },
      { kind: "put", strike: 25200, shares: -975, entry: 70, price: 68, pnl: 1950 },
      { kind: "call", strike: 25400, shares: -975, entry: 75, price: 75, pnl: 0 },
      { kind: "call", strike: 26050, shares: 975, entry: 5, price: 5, pnl: 0 },
    ],
    shocks: [{ move_pct: -5, index: 24045, pnl: -480000 }],
  },
  trades: [
    {
      expiry: "2027-01-05",
      pnl: null,
      orders: [
        {
          date: "2027-01-04",
          time: "15:21",
          action: "sell",
          kind: "call",
          strike: 25400,
          shares: 975,
          price: 74.76,
          reason: "options are dear (D 1.31)",
        },
      ],
    },
  ],
  gauges: [],
  notes: [],
  months: [],
};

describe("options page", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("shows each account on its own, marked as paper", async () => {
    vi.spyOn(screens, "options").mockResolvedValue({ accounts: [open, empty] });
    render(<Options zone="Asia/Kolkata" />);
    expect(await screen.findByText("The four accounts so far")).toBeInTheDocument();
    expect(screen.getByText(/1 trades still open/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "Paper trading" }));
    expect(screen.getByText("Put sold ↑")).toBeInTheDocument();
    expect(screen.getByText("below ₹1,050.50")).toBeInTheDocument();
    expect(screen.getByText(/some trades would have to close/)).toBeInTheDocument();
    expect(screen.getAllByText("PAPER").length).toBeGreaterThan(3);
    fireEvent.click(screen.getByRole("tab", { name: "WRT other" }));
    expect(screen.getByText("Not open.")).toBeInTheDocument();
  });

  it("leads with the Nifty account and its open trade", async () => {
    vi.spyOn(screens, "options").mockResolvedValue({ nifty, accounts: [] });
    render(<Options zone="Asia/Kolkata" />);
    expect(await screen.findByText("Open trade")).toBeInTheDocument();
    expect(screen.getByText("25,155", { exact: false })).toBeInTheDocument();
    expect(screen.getAllByText("protection")).toHaveLength(2);
    expect(screen.getByText("options are dear (D 1.31)")).toBeInTheDocument();
    expect(screen.queryByText(/four earlier accounts/)).not.toBeInTheDocument();
  });

  it("says when the next decision is, and when NSE did not answer", async () => {
    const quiet = { ...nifty, open: null, trades: [], problem: "live prices: HTTP 503" };
    vi.spyOn(screens, "options").mockResolvedValue({ nifty: quiet, accounts: [] });
    render(<Options zone="Asia/Kolkata" />);
    expect(await screen.findByText("No trade open")).toBeInTheDocument();
    expect(screen.getByText(/HTTP 503/)).toBeInTheDocument();
    expect(screen.getByText("No trades yet.")).toBeInTheDocument();
  });
});
