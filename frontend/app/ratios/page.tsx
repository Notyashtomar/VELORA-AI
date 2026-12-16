"use client";

import { Gate } from "@/components/gate";
import { TrendChart } from "@/components/charts";
import { Badge, Panel } from "@/components/ui";
import { useWorkspace } from "@/components/workspace";
import { multiple, pct } from "@/lib/format";

const GROUPS = [
  ["profitability", "Profitability"],
  ["liquidity", "Liquidity"],
  ["leverage", "Leverage"],
  ["efficiency", "Efficiency"],
  ["valuation", "Valuation"],
];

export default function RatiosPage() {
  return <Gate><Ratios /></Gate>;
}

function Ratios() {
  const { analysis } = useWorkspace();
  if (!analysis) return null;
  const ratios = analysis.ratios?.ratios || [];
  return (
    <div className="space-y-3">
      <Panel title="Industry benchmark">
        <p className="text-[12px] text-mist">{analysis.ratios?.industry_benchmark?.reason}</p>
      </Panel>
      {GROUPS.map(([key, label]) => {
        const rows = ratios.filter((item) => item.category === key);
        return (
          <Panel key={key} title={label}>
            <table className="w-full text-[12px]">
              <thead>
                <tr className="border-b border-line text-left text-[10px] uppercase tracking-[0.12em] text-mist">
                  <th className="py-2">Ratio</th>
                  <th>Formula</th>
                  <th>Status</th>
                  <th className="text-right">Latest</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.key} className="border-b border-line/70">
                    <td className="py-1.5 pr-3">{row.label}</td>
                    <td className="pr-3 font-mono text-[11px] text-mist">{row.formula}</td>
                    <td><Badge tone={row.applicability === "not_meaningful" ? "gold" : row.latest == null ? "down" : "neutral"}>{row.applicability === "not_meaningful" ? "Not meaningful" : row.latest == null ? "Unavailable" : "Calculated"}</Badge></td>
                    <td className="text-right font-mono tabular-nums">{row.unit === "percent" ? pct(row.latest) : multiple(row.latest)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {key === "profitability" && <div className="mt-3"><TrendChart data={trend(rows.filter((row) => ["gross_margin", "ebitda_margin", "net_margin"].includes(row.key)))} lines={[{ key: "gross_margin", color: "#8eb4ff" }, { key: "ebitda_margin", color: "#c6a36a" }, { key: "net_margin", color: "#6fbfa8" }]} /></div>}
          </Panel>
        );
      })}
    </div>
  );
}

function trend(rows: any[]) {
  const length = Math.max(...rows.map((row) => row.series?.length || 0), 0);
  return Array.from({ length }, (_, index) => {
    const point: Record<string, string | number | null> = { label: rows[0]?.series?.[index]?.fiscal_label || String(index + 1) };
    rows.forEach((row) => { point[row.key] = row.series?.[index]?.value ?? null; });
    return point;
  });
}
