import { ColorType, createChart, LineSeries, LineStyle } from "lightweight-charts";
import { useEffect, useRef } from "react";
import type { PaperPoint } from "../api";
import { formatLakhs } from "../format";

export const ACTUAL_COLOR = "#9a4b00";
export const EXPECTED_COLOR = "#5a6875";

/**
 * Account value against the straight-line target, one point per session. Both values come
 * from the backend; the chart only draws them. The legend is rendered by the caller.
 */
export function ValueChart({ points, label }: { points: PaperPoint[]; label: string }) {
  const holder = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = holder.current;
    if (!element || points.length === 0) return;
    const chart = createChart(element, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "#ffffff" },
        textColor: "#3a4754",
        fontFamily: "'IBM Plex Sans', system-ui, sans-serif",
      },
      grid: {
        vertLines: { color: "#eef1f4" },
        horzLines: { color: "#e3e8ed" },
      },
      rightPriceScale: { borderColor: "#c9d1d9" },
      timeScale: { borderColor: "#c9d1d9" },
      localization: { priceFormatter: (v: number) => formatLakhs(v) },
    });
    const line = (color: string, width: 2 | 3, style: LineStyle) =>
      chart.addSeries(LineSeries, {
        color,
        lineWidth: width,
        lineStyle: style,
        priceLineVisible: false,
        lastValueVisible: true,
        pointMarkersVisible: points.length < 3,
      });
    line(EXPECTED_COLOR, 2, LineStyle.Dashed).setData(
      points
        .filter((p) => p.expected !== null)
        .map((p) => ({ time: p.date, value: p.expected as number })),
    );
    line(ACTUAL_COLOR, 3, LineStyle.Solid).setData(
      points
        .filter((p) => p.equity !== null)
        .map((p) => ({ time: p.date, value: p.equity as number })),
    );
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [points]);

  if (points.length === 0) return <p className="muted">No points yet.</p>;
  return <div ref={holder} className="chart chart-curve" role="img" aria-label={label} />;
}
