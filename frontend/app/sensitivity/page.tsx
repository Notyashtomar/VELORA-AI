"use client";

import { Gate } from "@/components/gate";
import { Notice, Panel } from "@/components/ui";
import { useWorkspace } from "@/components/workspace";
import { pct, sharePrice } from "@/lib/format";

export default function SensitivityPage() {
  return <Gate><Sensitivity /></Gate>;
}

function Sensitivity() {
  const { analysis } = useWorkspace();
  if (!analysis) return null;
  const matrices = analysis.sensitivity?.matrices || {};
  if (analysis.sensitivity?.status !== "ok") return <Notice tone="bad">{analysis.sensitivity?.reason || "Sensitivity is unavailable."}</Notice>;
  return (
    <div className="space-y-3">
      <Matrix title="WACC versus terminal growth — implied share price" matrix={matrices.wacc_growth} currency={analysis.currency} rowLabel="WACC" />
      <Matrix title="Revenue growth versus EBITDA margin — implied share price" matrix={matrices.growth_margin} currency={analysis.currency} rowLabel="Revenue growth" percent />
      <Matrix title="EBITDA margin versus WACC — implied share price" matrix={matrices.margin_wacc} currency={analysis.currency} rowLabel="EBITDA margin" percent />
      <Matrix title="WACC versus exit multiple — implied share price" matrix={matrices.exit_multiple} currency={analysis.currency} rowLabel="WACC" />
    </div>
  );
}

function Matrix({ title, matrix, currency, rowLabel, percent = false }: { title: string; matrix: any; currency?: string; rowLabel: string; percent?: boolean }) {
  if (!matrix) return null;
  const prices = (matrix.rows || []).flatMap((row: any) => row.cells.map((cell: any) => cell.share_price).filter((value: number | null) => value != null));
  const min = Math.min(...prices);
  const max = Math.max(...prices);
  return (
    <Panel title={title}>
      <p className="mb-2 text-[11px] text-mist">{matrix.note}</p>
      <div className="overflow-auto">
        <table className="w-full min-w-[640px] text-[12px]">
          <thead>
            <tr>
              <th className="px-2 py-1 text-left text-[10px] uppercase tracking-[0.12em] text-mist">{rowLabel}</th>
              {(matrix.column_axis || []).map((column: number) => <th key={column} className="px-2 py-1 text-right font-mono text-mist">{percent ? pct(column) : column > 1 ? `${column.toFixed(1)}x` : pct(column)}</th>)}
            </tr>
          </thead>
          <tbody>
            {(matrix.rows || []).map((row: any) => (
              <tr key={row.wacc ?? row.value}>
                <td className="px-2 py-1 font-mono">{percent ? pct(row.value) : pct(row.wacc ?? row.value)}</td>
                {row.cells.map((cell: any, index: number) => (
                  <td key={index} className="border border-line/60 px-2 py-1 text-right font-mono" style={{ background: shade(cell.share_price, min, max), outline: cell.is_base ? "1px solid #c6a36a" : undefined }} title={cell.reason || ""}>
                    {cell.share_price == null ? "—" : sharePrice(cell.share_price)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

function shade(value: number | null, min: number, max: number) {
  if (value == null || !Number.isFinite(min) || min === max) return "#172033";
  const t = (value - min) / (max - min);
  const alpha = 0.18 + t * 0.55;
  return `rgba(111, 191, 168, ${alpha})`;
}
