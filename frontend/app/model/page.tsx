"use client";

import { Gate } from "@/components/gate";
import { Badge, Notice, Panel } from "@/components/ui";
import { useWorkspace } from "@/components/workspace";
import { money, moneyUnit, pct } from "@/lib/format";

const DRIVERS: Array<{ key: string; label: string; percent?: boolean; single?: boolean }> = [
  { key: "revenue_growth", label: "Revenue growth", percent: true },
  { key: "gross_margin", label: "Gross margin", percent: true },
  { key: "ebitda_margin", label: "EBITDA margin", percent: true },
  { key: "da_pct_sales", label: "D&A % sales", percent: true },
  { key: "capex_pct_sales", label: "Capex % sales", percent: true },
  { key: "tax_rate", label: "Tax rate", percent: true },
  { key: "dso", label: "DSO" },
  { key: "dio", label: "DIO" },
  { key: "dpo", label: "DPO" },
  { key: "payout", label: "Payout", percent: true },
];

export default function ModelPage() {
  return <Gate><Model /></Gate>;
}

function Model() {
  const { analysis, assumptions, editAssumptions } = useWorkspace();
  if (!analysis || !assumptions) return null;
  const currency = analysis.currency;
  const model = analysis.model || {};
  const years = model.years || [];
  function setDriver(key: string, index: number, raw: string) {
    const parsed = raw === "" ? null : Number(raw);
    const spec = DRIVERS.find((item) => item.key === key);
    const value = parsed == null || Number.isNaN(parsed) ? null : spec?.percent ? parsed / 100 : parsed;
    const next = Array.isArray(assumptions[key]) ? [...assumptions[key]] : Array(5).fill(null);
    next[index] = value;
    editAssumptions({ ...assumptions, [key]: next });
  }
  function setScalar(key: string, raw: string, percent = false) {
    const parsed = raw === "" ? null : Number(raw);
    const value = parsed == null || Number.isNaN(parsed) ? null : percent ? parsed / 100 : parsed;
    editAssumptions({ ...assumptions, [key]: value, ...(key === "interest_rate" ? { cost_of_debt: value } : {}) });
  }
  return (
    <div className="grid grid-cols-[320px_1fr] gap-3">
      <div className="space-y-3">
        <Panel title="Forecast drivers">
          <p className="mb-2 text-[11px] leading-4 text-mist">Method {assumptions.forecast_method}. Provenance is shown beside each driver. Editing recalculates the three statements.</p>
          <label className="mb-2 block text-[12px] text-mist">Interest rate
            <input className="mt-1 w-full border border-line bg-ink px-2 py-1 font-mono text-paper" value={assumptions.interest_rate == null ? "" : (assumptions.interest_rate * 100).toFixed(2)} onChange={(event) => setScalar("interest_rate", event.target.value, true)} />
          </label>
          <div className="space-y-2">
            {DRIVERS.map((driver) => (
              <div key={driver.key}>
                <div className="mb-1 flex items-center justify-between text-[11px] text-mist">
                  <span>{driver.label}</span>
                  <Badge tone="gold">{analysis.assumption_provenance?.[driver.key] || "assumption"}</Badge>
                </div>
                <div className="grid grid-cols-5 gap-1">
                  {(assumptions[driver.key] || []).slice(0, 5).map((value: number | null, index: number) => (
                    <input key={index} className="border border-line bg-ink px-1 py-1 text-center font-mono text-[11px]" value={value == null ? "" : driver.percent ? (value * 100).toFixed(1) : value.toFixed(1)} onChange={(event) => setDriver(driver.key, index, event.target.value)} />
                  ))}
                </div>
              </div>
            ))}
          </div>
        </Panel>
        <Panel title="Reconciliation">
          <Check name="Balance sheet" ok={model.checks?.balance_sheet?.ok} />
          <Check name="Cash flow" ok={model.checks?.cash_flow?.ok} />
          <Check name="Debt schedule" ok={model.checks?.debt?.ok} />
          <Check name="Equity rollforward" ok={model.checks?.equity?.ok} />
          <p className="mt-2 text-[11px] leading-4 text-mist">{model.plug_policy || "The forecast is blocked, so no plug policy was applied."}</p>
        </Panel>
      </div>
      <div className="space-y-3">
        {model.status !== "ok" && <Notice tone="bad">Forecast blocked. Missing: {(model.missing || []).join(", ") || "see warnings"}.</Notice>}
        <Panel title={`Integrated statements · ${moneyUnit(currency)} · ${analysis.currency || ""}`}>
          <div className="overflow-auto">
            <table className="w-full min-w-[760px] text-[12px]">
              <thead>
                <tr className="border-b border-line text-[10px] uppercase tracking-[0.12em] text-mist">
                  <th className="py-2 text-left">Line</th>
                  {years.map((year: any) => <th key={year.fiscal_label} className="py-2 text-right">{year.fiscal_label}</th>)}
                </tr>
              </thead>
              <tbody>
                {["revenue", "ebitda", "ebit", "net_income", "cash", "debt", "equity", "fcff", "balance_difference"].map((key) => (
                  <tr key={key} className="border-b border-line/70">
                    <td className="py-1.5 capitalize">{key.replaceAll("_", " ")}</td>
                    {years.map((year: any) => <td key={year.fiscal_label + key} className="py-1.5 text-right font-mono tabular-nums">{key.includes("difference") ? money(year[key], currency, 2) : key === "fcff" && year.phase === "historical" ? "—" : money(year[key], currency)}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
        {model.definitions && <Panel title="Definitions"><p className="text-[12px] leading-5 text-mist">FCFF: {model.definitions.fcff}. NWC: {model.definitions.nwc}. Tax: {model.definitions.tax}</p></Panel>}
      </div>
    </div>
  );
}

function Check({ name, ok }: { name: string; ok?: boolean }) {
  return <div className="flex items-center justify-between border-b border-line/70 py-1 text-[12px]"><span>{name}</span><Badge tone={ok ? "up" : "down"}>{ok ? "Passes" : "Check"}</Badge></div>;
}
