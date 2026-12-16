"use client";

import { Gate } from "@/components/gate";
import { Badge, Notice, Panel, Stat } from "@/components/ui";
import { useWorkspace } from "@/components/workspace";
import { money, pct, sharePrice, num } from "@/lib/format";

export default function DcfPage() {
  return <Gate><Dcf /></Gate>;
}

function Dcf() {
  const { analysis, assumptions, editAssumptions } = useWorkspace();
  if (!analysis || !assumptions) return null;
  const wacc = analysis.wacc || {};
  const dcf = analysis.dcf || {};
  const currency = analysis.currency;
  function setRate(key: string, raw: string) {
    const value = raw === "" ? null : Number(raw) / 100;
    editAssumptions({ ...assumptions, [key]: Number.isNaN(value as number) ? null : value });
  }
  return (
    <div className="space-y-3">
      {dcf.status !== "ok" && <Notice tone="bad">{dcf.reason || "DCF is blocked."}</Notice>}
      <div className="grid grid-cols-4 gap-2">
        <Stat label="WACC" value={pct(wacc.wacc)} hint={wacc.source || wacc.status} />
        <Stat label="Enterprise value" value={money(dcf.enterprise_value, currency)} />
        <Stat label="Equity value" value={money(dcf.equity_value, currency)} />
        <Stat label="Implied price" value={sharePrice(dcf.implied_share_price)} tone={dcf.upside > 0 ? "up" : "down"} hint={pct(dcf.upside)} />
      </div>
      <div className="grid grid-cols-[300px_1fr] gap-3">
        <Panel title="WACC inputs">
          <Rate label="Risk-free rate" value={assumptions.risk_free_rate} provenance={analysis.assumption_provenance?.risk_free_rate} onChange={(value) => setRate("risk_free_rate", value)} />
          <label className="mt-2 block text-[12px] text-mist">Beta
            <input className="mt-1 w-full border border-line bg-ink px-2 py-1 font-mono" value={assumptions.beta ?? ""} onChange={(event) => editAssumptions({ ...assumptions, beta: event.target.value === "" ? null : Number(event.target.value) })} />
          </label>
          <Rate label="Equity risk premium" value={assumptions.equity_risk_premium} provenance={analysis.assumption_provenance?.equity_risk_premium} onChange={(value) => setRate("equity_risk_premium", value)} />
          <Rate label="Pre-tax cost of debt" value={assumptions.cost_of_debt} provenance={analysis.assumption_provenance?.cost_of_debt} onChange={(value) => setRate("cost_of_debt", value)} />
          <Rate label="Tax rate" value={assumptions.wacc_tax_rate} provenance={analysis.assumption_provenance?.tax_rate} onChange={(value) => setRate("wacc_tax_rate", value)} />
          <Rate label="Terminal growth" value={assumptions.terminal_growth} provenance="assumption_default" onChange={(value) => setRate("terminal_growth", value)} />
          <label className="mt-2 block text-[12px] text-mist">Terminal method
            <select className="mt-1 w-full border border-line bg-ink px-2 py-1" value={assumptions.terminal_method} onChange={(event) => editAssumptions({ ...assumptions, terminal_method: event.target.value })}>
              <option value="gordon">Gordon growth</option>
              <option value="exit_multiple">Exit multiple</option>
            </select>
          </label>
          {assumptions.terminal_method === "exit_multiple" && (
            <label className="mt-2 block text-[12px] text-mist">Exit multiple
              <input className="mt-1 w-full border border-line bg-ink px-2 py-1 font-mono" value={assumptions.exit_multiple ?? ""} onChange={(event) => editAssumptions({ ...assumptions, exit_multiple: event.target.value === "" ? null : Number(event.target.value) })} />
            </label>
          )}
          <p className="mt-3 text-[11px] leading-4 text-mist">{wacc.formulas?.wacc}</p>
          {(wacc.notes || []).map((note: string) => <p key={note} className="mt-1 text-[11px] leading-4 text-mist">{note}</p>)}
        </Panel>
        <div className="space-y-3">
          <Panel title="Unlevered free cash flow">
            <table className="w-full text-[12px]">
              <thead><tr className="text-left text-[10px] uppercase tracking-[0.12em] text-mist"><th>Year</th><th className="text-right">FCFF</th><th className="text-right">Discount factor</th><th className="text-right">Present value</th></tr></thead>
              <tbody>
                {(dcf.years || []).map((year: any) => (
                  <tr key={year.year_index} className="border-t border-line/70">
                    <td className="py-1">Year {year.year_index}</td>
                    <td className="text-right font-mono">{money(year.fcff, currency)}</td>
                    <td className="text-right font-mono">{year.discount_factor?.toFixed(3)}</td>
                    <td className="text-right font-mono">{money(year.present_value, currency)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-2 text-[11px] text-mist">{dcf.formulas?.fcff}</p>
          </Panel>
          <Panel title="Valuation bridge">
            <table className="w-full text-[12px]">
              <tbody>
                {(dcf.bridge || []).map((row: any) => (
                  <tr key={row.label} className="border-t border-line/70">
                    <td className="py-1.5">{row.label}</td>
                    <td className="text-right font-mono">{row.label.toLowerCase().includes("price") ? sharePrice(row.value) : row.label.toLowerCase().includes("share count") ? num(row.value, 2) : money(row.value, currency)}</td>
                    <td className="pl-3 text-right"><Badge tone={row.kind === "derived" ? "gold" : "neutral"}>{row.kind}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-2 text-[11px] leading-4 text-mist">{dcf.net_debt_basis}</p>
            <p className="text-[11px] leading-4 text-mist">{dcf.share_basis}</p>
          </Panel>
        </div>
      </div>
    </div>
  );
}

function Rate({ label, value, provenance, onChange }: { label: string; value: number | null; provenance?: string; onChange: (value: string) => void }) {
  return (
    <label className="mt-2 block text-[12px] text-mist">{label} <span className="text-gold">{provenance}</span>
      <input className="mt-1 w-full border border-line bg-ink px-2 py-1 font-mono text-paper" value={value == null ? "" : (value * 100).toFixed(2)} onChange={(event) => onChange(event.target.value)} />
    </label>
  );
}
