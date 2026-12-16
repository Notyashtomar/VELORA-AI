"use client";

import { Gate } from "@/components/gate";
import { TrendChart } from "@/components/charts";
import { Panel } from "@/components/ui";
import { useWorkspace } from "@/components/workspace";
import { money, pct, sharePrice } from "@/lib/format";

const FIELDS = [
  ["revenue_growth_delta", "Revenue growth delta", true],
  ["ebitda_margin_delta", "EBITDA margin delta", true],
  ["capex_pct_delta", "Capex % delta", true],
  ["wacc_delta", "WACC delta", true],
  ["terminal_growth_delta", "Terminal growth delta", true],
  ["dso_delta", "DSO delta, days", false],
] as const;

export default function ScenariosPage() {
  return <Gate><Scenarios /></Gate>;
}

function Scenarios() {
  const { analysis, assumptions, editAssumptions } = useWorkspace();
  if (!analysis || !assumptions) return null;
  const cases = analysis.scenarios?.cases || [];
  function edit(name: string, key: string, raw: string, percent: boolean) {
    const parsed = raw === "" ? 0 : Number(raw);
    const value = percent ? parsed / 100 : parsed;
    editAssumptions({
      ...assumptions,
      scenarios: {
        ...assumptions.scenarios,
        [name]: { ...assumptions.scenarios?.[name], [key]: value },
      },
    });
  }
  return (
    <div className="space-y-3">
      <p className="text-[12px] text-mist">{analysis.scenarios?.note} Scenario drivers are assumptions. They are applied to the base case and can be edited.</p>
      <div className="grid grid-cols-3 gap-3">
        {cases.map((item: any) => (
          <Panel key={item.name} title={item.label}>
            <div className="space-y-2">
              {FIELDS.map(([key, label, percent]) => (
                <label key={key} className="block text-[11px] text-mist">{label}
                  <input className="mt-1 w-full border border-line bg-ink px-2 py-1 font-mono text-paper" value={display(item.preset?.[key], percent)} onChange={(event) => edit(item.name, key, event.target.value, percent)} />
                </label>
              ))}
            </div>
            <dl className="mt-3 space-y-1 text-[12px]">
              <Row label="Status" value={item.status} />
              <Row label="WACC" value={pct(item.wacc)} />
              <Row label="Implied price" value={sharePrice(item.dcf?.implied_share_price)} />
              <Row label="Upside" value={pct(item.dcf?.upside)} />
              <Row label="Equity value" value={money(item.dcf?.equity_value, analysis.currency)} />
            </dl>
          </Panel>
        ))}
      </div>
      <Panel title="Implied share price">
        <TrendChart data={cases.map((item: any) => ({ label: item.label, price: item.dcf?.implied_share_price }))} bars={[{ key: "price", color: "#c6a36a" }]} height={200} />
      </Panel>
    </div>
  );
}

function display(value: number | undefined, percent: boolean) {
  if (value === undefined || value === null) return "";
  return percent ? (value * 100).toFixed(2) : String(value);
}

function Row({ label, value }: { label: string; value: string }) {
  return <div className="flex justify-between gap-3"><dt className="text-mist">{label}</dt><dd className="font-mono">{value}</dd></div>;
}
