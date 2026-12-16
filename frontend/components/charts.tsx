"use client";

import { Bar, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const tooltipStyle = { background: "#101826", border: "1px solid #2a3850", fontSize: 12 };

export function TrendChart({ data, bars, lines, height = 220 }: { data: Array<Record<string, string | number | null>>; bars?: Array<{ key: string; color: string }>; lines?: Array<{ key: string; color: string }>; height?: number }) {
  if (!data.length) return <div className="text-[12px] text-mist">No series to plot.</div>;
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid stroke="#243049" vertical={false} />
          <XAxis dataKey="label" stroke="#93a1b8" fontSize={11} tickLine={false} />
          <YAxis stroke="#93a1b8" fontSize={11} tickLine={false} axisLine={false} width={48} />
          <Tooltip contentStyle={tooltipStyle} />
          {bars?.map((bar) => <Bar key={bar.key} dataKey={bar.key} fill={bar.color} maxBarSize={28} />)}
          {lines?.map((line) => <Line key={line.key} dataKey={line.key} stroke={line.color} strokeWidth={1.6} dot={false} />)}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

export function PriceChart({ dates, close }: { dates: string[]; close: number[] }) {
  const data = dates.map((date, index) => ({ label: date.slice(0, 7), close: close[index] }));
  return <TrendChart data={data} lines={[{ key: "close", color: "#c6a36a" }]} />;
}
