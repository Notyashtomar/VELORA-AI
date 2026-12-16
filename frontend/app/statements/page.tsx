"use client";

import { useState } from "react";
import { Gate } from "@/components/gate";
import { StatementTable } from "@/components/statements";
import { Badge, Panel } from "@/components/ui";
import { useWorkspace } from "@/components/workspace";
import { moneyUnit } from "@/lib/format";

const TABS = [
  ["income_statement", "Income statement"],
  ["balance_sheet", "Balance sheet"],
  ["cash_flow", "Cash flow"],
] as const;

export default function StatementsPage() {
  return <Gate><Statements /></Gate>;
}

function Statements() {
  const { analysis } = useWorkspace();
  const [tab, setTab] = useState<(typeof TABS)[number][0]>("income_statement");
  if (!analysis) return null;
  const block = analysis.statements.statements?.[tab] || {};
  const lines = Object.entries(block).filter(([key]) => key !== "ordinary_shares" && key !== "diluted_shares");
  const anchor = lines.flatMap(([, line]) => line.values || []).reduce((max, value) => Math.max(max, Math.abs(Number(value) || 0)), 0);
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        {TABS.map(([key, label]) => (
          <button key={key} onClick={() => setTab(key)} className={`border px-2 py-1 text-[12px] ${tab === key ? "border-gold text-gold" : "border-line text-mist"}`}>{label}</button>
        ))}
        <Badge>{analysis.basis || "consolidated"}</Badge>
        <span className="text-[12px] text-mist">{moneyUnit(analysis.currency, anchor)} · {analysis.statements.provider} · {analysis.statements.retrieved_at}</span>
      </div>
      <Panel title={`${TABS.find((item) => item[0] === tab)?.[1]} · blank cells were not reported`}>
        <StatementTable periods={analysis.statements.periods || []} lines={lines} currency={analysis.currency} anchor={anchor} />
      </Panel>
      <Panel title="Quality">
        <p className="text-[13px]">Grade {analysis.quality?.grade} · score {analysis.quality?.score} · coverage {(analysis.quality?.coverage * 100).toFixed(0)}% · periods {analysis.quality?.periods} of {analysis.quality?.periods_requested}</p>
        <ul className="mt-2 space-y-1 text-[12px] text-mist">{(analysis.quality?.issues || []).map((issue: string) => <li key={issue}>{issue}</li>)}</ul>
      </Panel>
    </div>
  );
}
