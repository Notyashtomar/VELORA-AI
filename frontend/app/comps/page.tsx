"use client";

import { useState } from "react";
import { Gate } from "@/components/gate";
import { Badge, Button, Notice, Panel } from "@/components/ui";
import { useWorkspace } from "@/components/workspace";
import { money, multiple } from "@/lib/format";

export default function CompsPage() {
  return <Gate><Comps /></Gate>;
}

function Comps() {
  const { analysis, runComps, loading } = useWorkspace();
  const [peers, setPeers] = useState("");
  if (!analysis) return null;
  const suggestions = analysis.peer_suggestions || [];
  const comps = analysis.comps;
  return (
    <div className="space-y-3">
      <Panel title="Peer set">
        <p className="text-[12px] leading-5 text-mist">Suggestions are ticker lists only. Financials are retrieved when you run the set. A bank is excluded from an industrial set, and the reverse. Mixed currencies are not averaged in absolute terms.</p>
        <div className="mt-2 flex flex-wrap gap-2">
          {suggestions.map((ticker) => <Badge key={ticker}>{ticker}</Badge>)}
          {suggestions.length === 0 && <span className="text-[12px] text-mist">No suggested peers for this ticker. Enter tickers below.</span>}
        </div>
        <div className="mt-3 flex gap-2">
          <input className="flex-1 border border-line bg-ink px-2 py-1 text-[13px]" placeholder="MSFT, GOOGL" value={peers} onChange={(event) => setPeers(event.target.value)} />
          <Button kind="gold" disabled={loading} onClick={() => runComps((peers || suggestions.join(",")).split(/[\s,]+/).filter(Boolean))}>Run comparables</Button>
        </div>
      </Panel>
      {!comps && <Notice tone="info">Comparable statistics are not in this view until you run the peer set. They are not estimated from the target alone.</Notice>}
      {comps && (
        <>
          {(comps.warnings || []).map((warning: string) => <Notice key={warning}>{warning}</Notice>)}
          <Panel title="Trading multiples">
            <div className="overflow-auto">
              <table className="w-full min-w-[860px] text-[12px]">
                <thead>
                  <tr className="text-left text-[10px] uppercase tracking-[0.12em] text-mist">
                    {["Company", "Currency", "EV", "Revenue", "EBITDA", "P/E", "EV/EBITDA", "EV/Revenue"].map((heading) => <th key={heading} className="py-2 pr-2">{heading}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {[comps.target, ...(comps.peers || [])].filter(Boolean).map((row: any) => (
                    <tr key={row.ticker} className="border-t border-line/70">
                      <td className="py-1.5 pr-2">{row.ticker}{row.error ? ` — ${row.error}` : ""}</td>
                      <td>{row.currency || "—"}</td>
                      <td className="font-mono">{money(row.enterprise_value?.value, row.currency)} <Kind kind={row.enterprise_value?.kind} /></td>
                      <td className="font-mono">{money(row.revenue?.value, row.currency)}</td>
                      <td className="font-mono">{money(row.ebitda?.value, row.currency)}</td>
                      <td className="font-mono">{multiple(row.multiples?.pe?.value)}</td>
                      <td className="font-mono">{multiple(row.multiples?.ev_ebitda?.value)}</td>
                      <td className="font-mono">{multiple(row.multiples?.ev_revenue?.value)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
          <Panel title="Peer statistics, target excluded">
            <table className="w-full text-[12px]">
              <thead><tr className="text-left text-[10px] uppercase tracking-[0.12em] text-mist"><th>Multiple</th><th>N</th><th className="text-right">Median</th><th className="text-right">Mean</th><th className="text-right">Min</th><th className="text-right">Max</th></tr></thead>
              <tbody>
                {Object.entries(comps.statistics || {}).map(([key, stat]: any) => (
                  <tr key={key} className="border-t border-line/70">
                    <td className="py-1">{stat.label}</td>
                    <td>{stat.count ?? "—"}</td>
                    <td className="text-right font-mono">{multiple(stat.median)}</td>
                    <td className="text-right font-mono">{multiple(stat.mean)}</td>
                    <td className="text-right font-mono">{multiple(stat.min)}</td>
                    <td className="text-right font-mono">{multiple(stat.max)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
          <Panel title="Implied valuation at peer median">
            <table className="w-full text-[12px]">
              <thead><tr className="text-left text-[10px] uppercase tracking-[0.12em] text-mist"><th>Method</th><th>Status</th><th className="text-right">Enterprise value</th><th className="text-right">Equity value</th></tr></thead>
              <tbody>
                {(comps.implied || []).map((row: any) => (
                  <tr key={row.method} className="border-t border-line/70">
                    <td className="py-1">{row.label}</td>
                    <td>{row.status}{row.reason ? ` — ${row.reason}` : ""}</td>
                    <td className="text-right font-mono">{money(row.enterprise_value, analysis.currency)}</td>
                    <td className="text-right font-mono">{money(row.equity_value, analysis.currency)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
        </>
      )}
    </div>
  );
}

function Kind({ kind }: { kind?: string }) {
  if (!kind) return null;
  return <span className="text-[10px] uppercase text-mist">{kind}</span>;
}
