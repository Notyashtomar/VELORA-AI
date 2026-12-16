"use client";

import { useState } from "react";
import { Gate } from "@/components/gate";
import { Button, Panel } from "@/components/ui";
import { useWorkspace } from "@/components/workspace";
import { downloadExport } from "@/lib/api";
import { pct, sharePrice } from "@/lib/format";

export default function ReportsPage() {
  return <Gate><Reports /></Gate>;
}

function Reports() {
  const { analysis, assumptions, ticker } = useWorkspace();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  if (!analysis || !ticker) return null;
  async function download(format: "xlsx" | "pdf" | "csv") {
    setBusy(format);
    setError(null);
    try {
      await downloadExport(ticker, format, assumptions);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed");
    } finally {
      setBusy(null);
    }
  }
  const dcf = analysis.dcf || {};
  return (
    <div className="space-y-3">
      <Panel title="Exports">
        <p className="mb-3 max-w-3xl text-[12px] leading-5 text-mist">The Excel file stores historical statements as values and builds the forecast, WACC, discount factors and balance check with formulas. The PDF is a research note grounded in this file. The CSV archive separates statements, ratios, the forecast, valuation and sources.</p>
        <div className="flex gap-2">
          <Button kind="gold" disabled={busy !== null} onClick={() => download("xlsx")}>{busy === "xlsx" ? "Preparing…" : "Excel model"}</Button>
          <Button kind="solid" disabled={busy !== null} onClick={() => download("pdf")}>{busy === "pdf" ? "Preparing…" : "PDF report"}</Button>
          <Button disabled={busy !== null} onClick={() => download("csv")}>{busy === "csv" ? "Preparing…" : "CSV archive"}</Button>
        </div>
        {error && <p className="mt-2 text-[12px] text-down">{error}</p>}
      </Panel>
      <Panel title="Valuation summary">
        <div className="grid grid-cols-2 gap-2 text-[13px] md:grid-cols-4">
          <Item label="Company" value={analysis.profile?.name} />
          <Item label="Implied price" value={sharePrice(dcf.implied_share_price)} />
          <Item label="Market price" value={sharePrice(analysis.profile?.share_price)} />
          <Item label="Upside" value={pct(dcf.upside)} />
        </div>
      </Panel>
      <Panel title="Sources included in the export">
        <ul className="space-y-1 text-[12px] text-mist">
          {(analysis.sources || []).map((source: any) => <li key={source.item}>{source.item}: {source.source} · {source.retrieved_at} · {source.kind}</li>)}
        </ul>
        <p className="mt-3 text-[12px] text-mist">{analysis.disclaimer}</p>
      </Panel>
    </div>
  );
}

function Item({ label, value }: { label: string; value: string }) {
  return <div className="border border-line px-3 py-2"><div className="text-[10px] uppercase tracking-[0.14em] text-mist">{label}</div><div className="mt-1 font-mono">{value}</div></div>;
}
