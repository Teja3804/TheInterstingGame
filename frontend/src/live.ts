// Live share prices for the open paper trades: Yahoo's public price stream (unofficial, no key),
// read straight by the browser. When it is unreachable the page keeps the figures the scheduled
// job published. Display only: nothing here is stored and no decision uses it.
import { useEffect, useMemo, useState } from "react";
import type { ExitsResponse, FuturesResponse } from "./api";

const STREAM = "wss://streamer.finance.yahoo.com/?version=2";
const REDRAW_MS = 500;
const QUIET_MS = 2 * 60 * 1000;

export interface Tick {
  price: number;
  time: number; // milliseconds, the time of the trade itself
}
export type Ticks = Record<string, Tick>;

/** Reads the three fields the page needs from Yahoo's binary message: 1 symbol, 2 price, 3 time. */
export function decodeTick(message: string): { symbol: string; tick: Tick } | null {
  try {
    const bytes = Uint8Array.from(atob(message), (c) => c.charCodeAt(0));
    const view = new DataView(bytes.buffer);
    let at = 0;
    const varint = () => {
      let value = 0n;
      for (let shift = 0n; at < bytes.length; shift += 7n) {
        const byte = bytes[at++] ?? 0;
        value |= BigInt(byte & 127) << shift;
        if (byte < 128) return value;
      }
      throw new Error("cut off");
    };
    let symbol = "";
    let price = NaN;
    let time = NaN;
    while (at < bytes.length) {
      const key = Number(varint());
      const field = key >> 3;
      const kind = key & 7;
      if (kind === 0) {
        const raw = varint();
        if (field === 3) time = Number((raw >> 1n) ^ -(raw & 1n));
      } else if (kind === 2) {
        const length = Number(varint());
        if (field === 1) symbol = new TextDecoder().decode(bytes.subarray(at, at + length));
        at += length;
      } else if (kind === 5) {
        if (field === 2) price = view.getFloat32(at, true);
        at += 4;
      } else if (kind === 1) {
        at += 8;
      } else return null;
    }
    if (time > 0 && time < 1e11) time *= 1000; // some messages use seconds
    return symbol && price > 0 && time > 0 ? { symbol, tick: { price, time } } : null;
  } catch {
    return null;
  }
}

const indiaDay = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" });

/** A price published with the page, and the share price it goes with. */
export interface Anchored {
  symbol: string;
  close_spot: number | null;
  price_as_of_utc: string | null;
}

/** How far the share has moved since the page's price (1 = not at all), or null when no usable
 * newer trade is known. Only trades after `asOf`, the last processed close, count. */
export function moveOf(row: Anchored, ticks: Ticks, asOf: string): number | null {
  const tick = ticks[row.symbol];
  if (!tick || !row.close_spot) return null;
  if (indiaDay.format(tick.time) <= asOf) return null;
  if (row.price_as_of_utc && tick.time <= Date.parse(row.price_as_of_utc)) return null;
  const moved = tick.price / row.close_spot;
  return moved < 0.6 || moved > 1.6 ? null : moved; // a split or a bad price, not a move
}

/** The Exit analysis page with the live prices put in: sold stocks and the trades held now. */
export function withLiveExits(data: ExitsResponse, ticks: Ticks): ExitsResponse {
  const asOf = data.as_of;
  if (!asOf) return data;
  return {
    ...data,
    exits: data.exits.map((e) => {
      const moved = moveOf(e, ticks, asOf);
      if (moved === null || e.price === null) return e;
      const price = e.price * moved;
      const sign = e.side === "long" ? 1 : -1;
      return {
        ...e,
        price,
        kept_gain: sign * (price - e.exit_price) * e.shares,
        move_pct: 100 * sign * (price / e.exit_price - 1),
      };
    }),
    comparisons: data.comparisons.map((c) => {
      if (!c.position) return c; // both sides are settled
      const p = c.position;
      const moved = moveOf(p, ticks, asOf);
      const sign = p.side === "long" ? 1 : -1;
      return {
        ...c,
        pnl:
          moved === null ? c.pnl : p.close_pnl + sign * p.close_price * (moved - 1) * p.shares,
        rivals: c.rivals.map((r) => {
          const change = moveOf(r, ticks, asOf);
          if (change === null || r.price === null || r.start_price === null) return r;
          const way = r.side === "long" ? 1 : -1;
          return { ...r, gain: way * (r.price * change - r.start_price) * r.shares };
        }),
      };
    }),
  };
}

/**
 * The account with the live prices put in. A futures price is its last close moved by as much as
 * the share has moved since; the evening NSE file settles the small difference.
 */
export function withLive(data: FuturesResponse, ticks: Ticks): FuturesResponse {
  const account = data.account;
  const before = data.positions ?? [];
  if (!account || before.length === 0) return data;
  let used = false;
  const positions = before.map((p) => {
    const moved = moveOf(p, ticks, account.as_of);
    const tick = ticks[p.symbol];
    if (moved === null || !tick) return p;
    used = true;
    const price = p.close_price * moved;
    const sign = p.side === "long" ? 1 : -1;
    return {
      ...p,
      price,
      price_as_of_utc: new Date(tick.time).toISOString(),
      pnl: p.close_pnl + sign * (price - p.close_price) * p.shares,
    };
  });
  if (!used) return data;
  const change = positions.reduce((sum, p, i) => sum + p.pnl - (before[i]?.pnl ?? 0), 0);
  const month = account.month_pnl + change;
  const rows = data.by_strategy?.rows.map((r) => {
    const open = positions.filter((p) => p.strategy === r.key).reduce((sum, p) => sum + p.pnl, 0);
    return { ...r, open, total: r.realised + open };
  });
  return {
    ...data,
    positions,
    account: {
      ...account,
      live: true,
      value: account.value + change,
      total_pnl: account.total_pnl + change,
      total_pnl_pct: (100 * (account.total_pnl + change)) / data.capital,
      month_pnl: month,
      month_left_to_target: Math.max(0, data.target_per_month - month),
      contract_value: positions.reduce((sum, p) => sum + p.price * p.shares, 0),
      backup: account.backup + change,
    },
    by_strategy: rows && { ...data.by_strategy, rows },
    months: data.months?.map((m, i, all) =>
      i === all.length - 1
        ? { ...m, profit: m.profit + change, pct: (100 * (m.profit + change)) / data.capital }
        : m,
    ),
  };
}

/** Subscribes to the symbols while the page is open. `last` is the time of the newest trade. */
export function useTicks(symbols: string[]): { ticks: Ticks; last: number | null } {
  const [ticks, setTicks] = useState<Ticks>({});
  const list = [...symbols].sort().join(",");
  useEffect(() => {
    if (!list || typeof WebSocket === "undefined") return;
    let socket: WebSocket | null = null;
    let retry: number | undefined;
    let wait = 2000;
    let stopped = false;
    let fresh: Ticks = {};
    let heard = Date.now();
    const connect = () => {
      if (stopped) return;
      heard = Date.now();
      const s = new WebSocket(STREAM);
      socket = s;
      s.onopen = () => s.send(JSON.stringify({ subscribe: list.split(",") }));
      s.onmessage = (event) => {
        heard = Date.now();
        wait = 2000;
        try {
          const found = decodeTick((JSON.parse(String(event.data)) as { message: string }).message);
          if (found) fresh[found.symbol] = found.tick;
        } catch {
          // Not a price message.
        }
      };
      s.onclose = () => {
        if (stopped || socket !== s) return;
        retry = window.setTimeout(connect, wait);
        wait = Math.min(wait * 2, 60_000);
      };
    };
    connect();
    const draw = window.setInterval(() => {
      if (Object.keys(fresh).length === 0) return;
      const add = fresh;
      fresh = {};
      setTicks((old) => ({ ...old, ...add }));
    }, REDRAW_MS);
    // Phones cut the connection while the page is in the background without saying so.
    const back = () => {
      if (document.visibilityState !== "visible") return;
      const open = socket?.readyState === WebSocket.OPEN && Date.now() - heard < QUIET_MS;
      if (open) return;
      window.clearTimeout(retry);
      const old = socket;
      socket = null;
      old?.close();
      connect();
    };
    document.addEventListener("visibilitychange", back);
    return () => {
      stopped = true;
      window.clearInterval(draw);
      window.clearTimeout(retry);
      document.removeEventListener("visibilitychange", back);
      socket?.close();
    };
  }, [list]);
  const last = useMemo(() => {
    const times = Object.values(ticks).map((t) => t.time);
    return times.length ? Math.max(...times) : null;
  }, [ticks]);
  return { ticks, last };
}
