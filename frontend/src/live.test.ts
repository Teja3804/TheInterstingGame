import { describe, expect, it } from "vitest";
import type { FuturesResponse } from "./api";
import { decodeTick, withLive } from "./live";

// A real message from the stream, 22 Dec 2026 10:43 India time.
const NIFTY = "CgVeTlNFSRUzrcZGGKD828LTaCoDTlNJMAk4AUUwJQS/ZYDzA8PYAQT1AoDzA8P9AjAlBL8=";
const at = (time: string) => Date.parse(time);

const data = {
  capital: 5_000_000,
  target_per_month: 200_000,
  account: {
    as_of: "2026-12-21",
    value: 4_999_000,
    total_pnl: -1000,
    month_pnl: -1000,
    backup: 4_800_000,
    live: false,
  },
  positions: [
    {
      symbol: "A.NS", side: "short", shares: 100, strategy: "ranking", close_price: 1010,
      close_spot: 1000, close_pnl: -500, price: 1010, pnl: -500, price_as_of_utc: null,
    },
    {
      symbol: "B.NS", side: "long", shares: 10, strategy: "ranking", close_price: 200,
      close_spot: 200, close_pnl: -500, price: 200, pnl: -500, price_as_of_utc: null,
    },
  ],
  by_strategy: { rows: [{ key: "ranking", realised: 0, open: -1000, total: -1000 }] },
  months: [{ month: "2026-12", profit: -1000, pct: -0.02 }],
} as unknown as FuturesResponse;

describe("live prices", () => {
  it("reads a real stream message", () => {
    const found = decodeTick(NIFTY);
    expect(found?.symbol).toBe("^NSEI");
    expect(found?.tick.price).toBeCloseTo(25430.6, 1);
    expect(new Date(found?.tick.time ?? 0).toISOString().slice(0, 13)).toBe("2026-12-22T05");
    expect(decodeTick("not a message")).toBeNull();
    expect(decodeTick(NIFTY.slice(0, 8))).toBeNull();
  });

  it("moves every figure by the same profit", () => {
    const now = at("2026-12-22T05:00:00Z");
    const live = withLive(data, { "A.NS": { price: 990, time: now } });
    // The share fell 1%, so the 1,010 future is taken to have fallen 1%: a short gains 10.10 each.
    expect(live.positions?.[0]?.price).toBeCloseTo(999.9);
    expect(live.positions?.[0]?.pnl).toBeCloseTo(-500 + 1010);
    expect(live.positions?.[1]?.pnl).toBe(-500);
    expect(live.account?.value).toBeCloseTo(4_999_000 + 1010);
    expect(live.account?.month_left_to_target).toBeCloseTo(200_000 - 10);
    expect(live.by_strategy?.rows[0]?.total).toBeCloseTo(10);
    expect(live.months?.[0]?.profit).toBeCloseTo(10);
    expect(live.account?.live).toBe(true);
  });

  it("ignores old, older-than-published and impossible prices", () => {
    const old = { "A.NS": { price: 990, time: at("2026-12-21T09:00:00Z") } };
    expect(withLive(data, old)).toBe(data);
    const jump = { "A.NS": { price: 200, time: at("2026-12-22T05:00:00Z") } };
    expect(withLive(data, jump)).toBe(data);
    const published = structuredClone(data);
    if (published.positions?.[0]) published.positions[0].price_as_of_utc = "2026-12-22T06:00:00Z";
    const late = { "A.NS": { price: 990, time: at("2026-12-22T05:00:00Z") } };
    expect(withLive(published, late)).toBe(published);
  });
});
