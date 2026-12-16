"use client";

import { money, pct } from "@/lib/format";
import { StatementLine } from "@/lib/api";
import { Badge } from "./ui";

export function StatementTable({ periods, lines, currency, mode = "money", anchor }: { periods: Array<{ fiscal_label: string }>; lines: Array<[string, StatementLine]>; currency?: string; mode?: "money" | "percent"; anchor?: number }) {
  return (
    <div className="overflow-auto">
      <table className="w-full min-w-[720px] text-[12px]">
        <thead>
          <tr className="border-b border-line text-left text-[10px] uppercase tracking-[0.12em] text-mist">
            <th className="px-2 py-2 font-medium">Line</th>
            <th className="px-2 py-2 font-medium">Kind</th>
            {periods.map((period) => <th key={period.fiscal_label} className="px-2 py-2 text-right font-medium">{period.fiscal_label}</th>)}
          </tr>
        </thead>
        <tbody>
          {lines.map(([key, line]) => (
            <tr key={key} className="border-b border-line/70">
              <td className="px-2 py-1.5">
                <div>{line.label}</div>
                <div className="text-[10px] text-mist">{line.source_field || "Not mapped"}</div>
              </td>
              <td className="px-2 py-1.5"><Badge tone={line.kind === "reported" || line.kind === "vendor" ? "neutral" : line.kind === "unavailable" ? "down" : "gold"}>{line.kind}</Badge></td>
              {periods.map((period, index) => (
                <td key={period.fiscal_label} className="px-2 py-1.5 text-right font-mono tabular-nums">
                  {mode === "percent" ? pct(line.values[index]) : money(line.values[index], currency, 1, anchor)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
